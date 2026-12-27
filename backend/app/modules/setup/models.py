"""Singleton store settings persistence model (TBL-003)."""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    text,
)
from sqlmodel import Field

from app.infrastructure.models import DatabaseModel


class StoreSettings(DatabaseModel, table=True):
    __tablename__ = "store_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_store_settings_singleton"),
        CheckConstraint("version >= 1", name="ck_store_settings_version"),
        CheckConstraint(
            "start_date IS NULL OR updated_by IS NOT NULL",
            name="ck_store_settings_set_by",
        ),
        CheckConstraint(
            "start_date IS NULL OR isfinite(start_date)",
            name="ck_store_settings_finite_date",
        ),
        CheckConstraint(
            "isfinite(created_at) AND isfinite(updated_at)",
            name="ck_store_settings_finite_time",
        ),
    )

    id: int = Field(
        default=1,
        sa_column=Column(
            BigInteger, primary_key=True, autoincrement=False, server_default=text("1")
        ),
    )
    start_date: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=text("CURRENT_TIMESTAMP"),
        ),
    )
    updated_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=text("CURRENT_TIMESTAMP"),
        ),
    )
    updated_by: int | None = Field(
        default=None,
        sa_column=Column(
            BigInteger,
            ForeignKey(
                "accounts.id",
                name="fk_store_settings_updated_by",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            nullable=True,
        ),
    )
    version: int = Field(
        default=1,
        sa_column=Column(BigInteger, nullable=False, server_default=text("1")),
    )
