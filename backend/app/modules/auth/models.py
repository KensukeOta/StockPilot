"""Authentication persistence models (TBL-001 and TBL-002).

Do not serialize these table models as public API responses.
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlmodel import Field

from app.infrastructure.models import DatabaseModel


class Account(DatabaseModel, table=True):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("email", name="uq_accounts_email"),
        CheckConstraint(
            "char_length(email) BETWEEN 1 AND 254",
            name="ck_accounts_email_nonempty",
        ),
        CheckConstraint(
            "char_length(password_hash) > 0",
            name="ck_accounts_password_hash_nonempty",
        ),
        CheckConstraint("version >= 1", name="ck_accounts_version"),
    )

    id: int | None = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    email: str = Field(sa_column=Column(String(254), nullable=False))
    password_hash: str = Field(repr=False, sa_column=Column(Text, nullable=False))
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, server_default=text("true")),
    )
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
    credentials_changed_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            server_default=text("CURRENT_TIMESTAMP"),
        ),
    )
    version: int = Field(
        default=1,
        sa_column=Column(BigInteger, nullable=False, server_default=text("1")),
    )


class AuthSession(DatabaseModel, table=True):
    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("token_digest", name="uq_sessions_token_digest"),
        CheckConstraint(
            "octet_length(token_digest) = 32", name="ck_sessions_digest_length"
        ),
        CheckConstraint(
            "absolute_expires_at = created_at + INTERVAL '12 hours'",
            name="ck_sessions_absolute_expiry",
        ),
        CheckConstraint(
            "last_activity_at >= created_at AND last_activity_at < absolute_expires_at",
            name="ck_sessions_activity",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_sessions_revoked_at",
        ),
        Index("ix_sessions_account_id", "account_id"),
        Index("ix_sessions_absolute_expires_at", "absolute_expires_at"),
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
                name="fk_sessions_account_id",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            nullable=False,
        ),
    )
    token_digest: bytes = Field(
        repr=False, sa_column=Column(LargeBinary, nullable=False)
    )
    created_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    last_activity_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    absolute_expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    revoked_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )
