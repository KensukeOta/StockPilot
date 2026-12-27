from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.dialects.postgresql import JSONB

from app.infrastructure.models import metadata
from app.modules.operations.models import SETUP_OPERATION, Operation
from app.modules.setup.models import StoreSettings


def test_setup_operation_metadata() -> None:
    assert StoreSettings.metadata is Operation.metadata is metadata
    settings = metadata.tables["store_settings"]
    operations = metadata.tables["operations"]
    assert {constraint.name for constraint in settings.constraints} == {
        "pk_store_settings",
        "fk_store_settings_updated_by",
        "ck_store_settings_singleton",
        "ck_store_settings_version",
        "ck_store_settings_set_by",
        "ck_store_settings_finite_date",
        "ck_store_settings_finite_time",
    }
    assert {constraint.name for constraint in operations.constraints} == {
        "pk_operations",
        "fk_operations_account_id",
        "uq_operations_account_key",
        "ck_operations_type",
        "ck_operations_digest_length",
        "ck_operations_owner_session",
        "ck_operations_status",
        "ck_operations_result_state",
        "ck_operations_finite_time",
        "ck_operations_result_shape",
    }
    assert settings.c.id.identity is None
    assert settings.c.id.autoincrement is False
    assert operations.c.id.identity is not None
    assert operations.c.id.identity.always
    assert not operations.c.owner_session_id.foreign_keys
    assert isinstance(operations.c.result_data.type, JSONB)
    assert operations.c.result_data.type.none_as_null
    assert not settings.indexes
    assert not operations.indexes
    for column in (settings.c.updated_by, operations.c.account_id):
        fk = next(iter(column.foreign_keys))
        assert fk.target_fullname == "accounts.id"
        assert fk.ondelete == fk.onupdate == "RESTRICT"


def test_setup_operation_defaults() -> None:
    settings = StoreSettings()
    assert settings.id == settings.version == 1
    assert settings.start_date is None
    assert settings.updated_by is None
    operation = Operation(
        account_id=1,
        request_key=uuid4(),
        operation_type=SETUP_OPERATION,
        request_digest=b"x" * 32,
        created_at=datetime.now(UTC),
        owner_session_id=2,
    )
    assert operation.status == "pending"
    assert operation.id is None
    assert operation.finished_at is None
    assert operation.result_data is None
    assert "request_digest" not in repr(operation)
    assert "result_data" not in repr(operation)
