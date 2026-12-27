"""Operation persistence (TBL-015); not a public response model."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    LargeBinary,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field

from app.infrastructure.models import DatabaseModel

# Extend this allowlist with an explicit migration as operations are introduced.
SETUP_OPERATION = "setup.set_start_date"


class Operation(DatabaseModel, table=True):
    __tablename__ = "operations"
    __table_args__ = (
        UniqueConstraint("account_id", "request_key", name="uq_operations_account_key"),
        CheckConstraint(
            "operation_type IN ('setup.set_start_date')",
            name="ck_operations_type",
        ),
        CheckConstraint(
            "octet_length(request_digest) = 32", name="ck_operations_digest_length"
        ),
        CheckConstraint("owner_session_id > 0", name="ck_operations_owner_session"),
        CheckConstraint(
            "status IN ('pending', 'success', 'failed')",
            name="ck_operations_status",
        ),
        CheckConstraint(
            "(status = 'pending' AND result_data IS NULL AND finished_at IS NULL) OR "
            "(status IN ('success', 'failed') AND result_data IS NOT NULL "
            "AND finished_at IS NOT NULL)",
            name="ck_operations_result_state",
        ),
        CheckConstraint(
            "isfinite(created_at) AND (finished_at IS NULL OR "
            "(isfinite(finished_at) AND finished_at >= created_at))",
            name="ck_operations_finite_time",
        ),
        CheckConstraint(
            "result_data IS NULL OR (jsonb_typeof(result_data) = 'object' "
            "AND jsonb_typeof(result_data->'http_status') = 'number' "
            "AND jsonb_typeof(result_data->'body') = 'object' "
            "AND ((status = 'success' AND "
            "result_data->>'http_status' ~ '^2[0-9]{2}$') OR "
            "(status = 'failed' AND result_data->>'http_status' ~ '^[45][0-9]{2}$'))) "
            "IS TRUE",
            name="ck_operations_result_shape",
        ),
    )

    id: int | None = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    account_id: int = Field(
        sa_column=Column(
            BigInteger,
            ForeignKey(
                "accounts.id",
                name="fk_operations_account_id",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            nullable=False,
        ),
    )
    request_key: UUID = Field(sa_column=Column(Uuid, nullable=False))
    operation_type: str = Field(sa_column=Column(String(64), nullable=False))
    request_digest: bytes = Field(
        repr=False, sa_column=Column(LargeBinary, nullable=False)
    )
    status: str = Field(
        default="pending",
        sa_column=Column(String(16), nullable=False, server_default=text("'pending'")),
    )
    result_data: dict[str, Any] | None = Field(
        default=None,
        repr=False,
        sa_column=Column(JSONB(none_as_null=True), nullable=True),
    )
    created_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    finished_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
    # Deliberately not a FK: session cleanup must not remove operation ownership.
    owner_session_id: int = Field(sa_column=Column(BigInteger, nullable=False))
