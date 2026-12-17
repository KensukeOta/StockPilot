"""Create accounts and sessions (TBL-001, TBL-002)."""

import sqlalchemy as sa

from alembic import op

revision = "0002_auth"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "credentials_changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "version", sa.BigInteger(), nullable=False, server_default=sa.text("1")
        ),
        sa.PrimaryKeyConstraint("id", name="pk_accounts"),
        sa.UniqueConstraint("email", name="uq_accounts_email"),
        sa.CheckConstraint(
            "char_length(email) BETWEEN 1 AND 254",
            name="ck_accounts_email_nonempty",
        ),
        sa.CheckConstraint(
            "char_length(password_hash) > 0",
            name="ck_accounts_password_hash_nonempty",
        ),
        sa.CheckConstraint("version >= 1", name="ck_accounts_version"),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("account_id", sa.BigInteger(), nullable=False),
        sa.Column("token_digest", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_sessions"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name="fk_sessions_account_id",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        sa.UniqueConstraint("token_digest", name="uq_sessions_token_digest"),
        sa.CheckConstraint(
            "octet_length(token_digest) = 32", name="ck_sessions_digest_length"
        ),
        sa.CheckConstraint(
            "absolute_expires_at = created_at + INTERVAL '12 hours'",
            name="ck_sessions_absolute_expiry",
        ),
        sa.CheckConstraint(
            "last_activity_at >= created_at AND last_activity_at < absolute_expires_at",
            name="ck_sessions_activity",
        ),
        sa.CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_sessions_revoked_at",
        ),
    )
    op.create_index("ix_sessions_account_id", "sessions", ["account_id"])
    op.create_index(
        "ix_sessions_absolute_expires_at", "sessions", ["absolute_expires_at"]
    )
    # Inactive accounts are retained; session cleanup is a separate operation.
    op.execute("REVOKE DELETE ON TABLE accounts FROM stockpilot_app")


def downgrade() -> None:
    # Destructive: this is for controlled migration reversal only.
    op.drop_table("sessions")
    op.drop_table("accounts")
