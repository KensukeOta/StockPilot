from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.api.errors import ApiError
from app.modules.operations.models import SETUP_OPERATION, Operation
from app.modules.operations.service import (
    OperationResult,
    _saved_status,
    _validate_result,
    operation_lock_keys,
    parse_request_key,
    request_fingerprint,
)


def test_request_key() -> None:
    key = uuid4()
    assert parse_request_key([str(key)]) == key
    assert parse_request_key([str(key).upper()]) == key


@pytest.mark.parametrize(
    "values",
    [
        [],
        ["not-uuid"],
        ["00000000000000000000000000000000"],
        [" 00000000-0000-0000-0000-000000000000"],
        ["00000000-0000-0000-0000-000000000000,abc"],
        ["00000000-0000-0000-0000-000000000000"] * 2,
    ],
)
def test_invalid_request_key(values: list[str]) -> None:
    with pytest.raises(ApiError) as error:
        parse_request_key(values)
    assert error.value.code == "VALIDATION_ERROR"


def test_fingerprint() -> None:
    first = request_fingerprint(
        SETUP_OPERATION, {"id": "1"}, {"b": 2, "a": "日本語"}, None
    )
    assert len(first) == 32
    assert first == request_fingerprint(
        SETUP_OPERATION, {"id": "1"}, {"a": "日本語", "b": 2}, None
    )
    for target, body, version in (
        ({"id": "2"}, {"a": "日本語", "b": 2}, None),
        ({"id": "1"}, {"a": "日本語", "b": 3}, None),
        ({"id": "1"}, {"a": "日本語", "b": 2}, "1"),
    ):
        assert first != request_fingerprint(SETUP_OPERATION, target, body, version)
    with pytest.raises(ValueError):
        request_fingerprint("unknown", {}, {}, None)
    for invalid in (float("nan"), float("inf"), {1: "x"}, ("tuple",)):
        with pytest.raises(ValueError):
            request_fingerprint(SETUP_OPERATION, {}, {"value": invalid}, None)


def test_lock_keys() -> None:
    key = UUID("12ed9e65-62c0-4cee-ac32-4c1a84114b08")
    result = operation_lock_keys(1, key)
    assert result == operation_lock_keys(1, key)
    assert result != operation_lock_keys(2, key)
    assert result != operation_lock_keys(1, UUID(int=1))
    assert all(-(2**31) <= value < 2**31 for value in result)


@pytest.mark.parametrize(
    "result",
    [
        OperationResult(400, {}),
        OperationResult(299, {"request_id": "old"}),
        OperationResult(200, {"invalid": float("nan")}),
    ],
)
def test_invalid_success_result(result: OperationResult) -> None:
    with pytest.raises(ValueError):
        _validate_result(result, success=True)


def test_result_snapshot() -> None:
    body = {"nested": {"items": [1]}}
    result = _validate_result(OperationResult(200, body), success=True)
    body["nested"]["items"].append(2)
    assert result.body == {"nested": {"items": [1]}}


def test_saved_status() -> None:
    row = Operation(
        account_id=1,
        request_key=uuid4(),
        operation_type=SETUP_OPERATION,
        request_digest=b"x" * 32,
        created_at=datetime.now(UTC),
        owner_session_id=2,
    )
    pending = _saved_status(row)
    assert pending.status == "pending"
    assert pending.result is None
    row.finished_at = row.created_at
    row.status = "success"
    row.result_data = {"http_status": 200, "body": {"version": "2"}}
    assert _saved_status(row).result == OperationResult(200, {"version": "2"})
    row.status = "failed"
    row.result_data = {"http_status": 409, "body": {"code": "INVALID_STATE"}}
    assert _saved_status(row).result == OperationResult(409, {"code": "INVALID_STATE"})
    row.result_data = {"http_status": 200, "body": {}}
    with pytest.raises(ApiError) as error:
        _saved_status(row)
    assert error.value.code == "INTERNAL_ERROR"
