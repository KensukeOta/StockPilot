"""Create store settings and operations (TBL-003, TBL-015)."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003_setup_operations"
down_revision = "0002_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "store_settings",
        sa.Column(
            "id",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("1"),
            autoincrement=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=True),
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
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "version", sa.BigInteger(), nullable=False, server_default=sa.text("1")
        ),
        sa.PrimaryKeyConstraint("id", name="pk_store_settings"),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["accounts.id"],
            name="fk_store_settings_updated_by",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        sa.CheckConstraint("id = 1", name="ck_store_settings_singleton"),
        sa.CheckConstraint("version >= 1", name="ck_store_settings_version"),
        sa.CheckConstraint(
            "start_date IS NULL OR updated_by IS NOT NULL",
            name="ck_store_settings_set_by",
        ),
        sa.CheckConstraint(
            "start_date IS NULL OR isfinite(start_date)",
            name="ck_store_settings_finite_date",
        ),
        sa.CheckConstraint(
            "isfinite(created_at) AND isfinite(updated_at)",
            name="ck_store_settings_finite_time",
        ),
    )
    op.execute("INSERT INTO store_settings (id) VALUES (1)")
    op.create_table(
        "operations",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("account_id", sa.BigInteger(), nullable=False),
        sa.Column("request_key", sa.Uuid(), nullable=False),
        sa.Column("operation_type", sa.String(64), nullable=False),
        sa.Column("request_digest", sa.LargeBinary(), nullable=False),
        sa.Column(
            "status", sa.String(16), nullable=False, server_default=sa.text("'pending'")
        ),
        sa.Column("result_data", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_session_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_operations"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name="fk_operations_account_id",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        sa.UniqueConstraint(
            "account_id", "request_key", name="uq_operations_account_key"
        ),
        sa.CheckConstraint(
            "operation_type IN ('setup.set_start_date')",
            name="ck_operations_type",
        ),
        sa.CheckConstraint(
            "octet_length(request_digest) = 32", name="ck_operations_digest_length"
        ),
        sa.CheckConstraint("owner_session_id > 0", name="ck_operations_owner_session"),
        sa.CheckConstraint(
            "status IN ('pending', 'success', 'failed')",
            name="ck_operations_status",
        ),
        sa.CheckConstraint(
            "(status = 'pending' AND result_data IS NULL AND finished_at IS NULL) OR "
            "(status IN ('success', 'failed') AND result_data IS NOT NULL "
            "AND finished_at IS NOT NULL)",
            name="ck_operations_result_state",
        ),
        sa.CheckConstraint(
            "isfinite(created_at) AND (finished_at IS NULL OR "
            "(isfinite(finished_at) AND finished_at >= created_at))",
            name="ck_operations_finite_time",
        ),
        sa.CheckConstraint(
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
    op.execute("REVOKE INSERT, UPDATE, DELETE ON store_settings FROM stockpilot_app")
    op.execute(
        "GRANT UPDATE (start_date, updated_at, updated_by, version) "
        "ON store_settings TO stockpilot_app"
    )
    op.execute("REVOKE UPDATE, DELETE ON operations FROM stockpilot_app")
    op.execute(
        "GRANT UPDATE (status, result_data, finished_at) "
        "ON operations TO stockpilot_app"
    )


def downgrade() -> None:
    # Destructive: only for a controlled reversal on a disposable test database.
    op.drop_table("operations")
    op.drop_table("store_settings")
