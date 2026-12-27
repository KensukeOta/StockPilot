from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

import app.modules.auth.router as auth
import app.modules.operations.router as operations
import app.modules.setup.router as setup
from app.api.errors import ApiError
from app.infrastructure.rate_limit import Decision
from app.modules.auth.sessions import Identity
from app.modules.operations.service import (
    OperationOutcome,
    OperationResult,
    OperationStatus,
)
from app.modules.setup.schemas import SetupResponse

BASE = "/api/v1/setup"
KEY = str(uuid4())
HEADERS = {
    "Origin": "http://localhost:3000",
    "X-StockPilot-CSRF": "1",
    "Idempotency-Key": KEY,
}
BODY = {"start_date": "2026-01-01", "expected_version": None}
IDENTITY = Identity(1, 2, "test@example.invalid")
DTO = {
    "start_date": "2026-01-01",
    "version": "2",
    "status": "in_progress",
    "active_count": 0,
    "initialized_count": 0,
    "uninitialized_count": 0,
    "can_change_start_date": True,
}


@pytest.fixture
def mocks(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock, Mock, Mock]:
    engine = Mock(spec=Engine)
    for module in (auth, setup, operations):
        monkeypatch.setattr(module, "_engine", Mock(return_value=engine))
    monkeypatch.setattr(
        auth, "check_rate_limit", Mock(return_value=Decision(True, 200))
    )
    verify = Mock(return_value=IDENTITY)
    monkeypatch.setattr(auth, "authenticate", verify)
    read = Mock(return_value=SetupResponse.model_validate(DTO))
    write = Mock(return_value=OperationOutcome(OperationResult(200, DTO), False))
    lookup = Mock(
        return_value=OperationStatus(uuid4(), "success", OperationResult(200, DTO))
    )
    monkeypatch.setattr(setup, "read_setup", read)
    monkeypatch.setattr(setup, "update_setup", write)
    monkeypatch.setattr(operations, "lookup_operation", lookup)
    return verify, read, write, lookup


def test_setup_routes(client: TestClient, mocks: tuple[Mock, Mock, Mock, Mock]) -> None:
    verify, read, write, _ = mocks
    response = client.get(BASE, headers={"X-StockPilot-Activity": "user"})
    assert response.json() == DTO
    assert response.headers["cache-control"] == "no-store"
    assert verify.call_args.kwargs == {"extend_idle": True}
    read.assert_called_once()
    response = client.put(BASE, json=BODY, headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == DTO
    assert str(write.call_args.args[2]) == KEY
    assert write.call_args.args[3].expected_version is None


@pytest.mark.parametrize(
    "mode", ["csrf", "type", "size", "key", "extra", "missing_version", "invalid_date"]
)
def test_invalid_update(
    client: TestClient, mocks: tuple[Mock, Mock, Mock, Mock], mode: str
) -> None:
    headers = dict(HEADERS)
    if mode == "csrf":
        headers.pop("Origin")
        response = client.put(BASE, json=BODY, headers=headers)
        expected = 403
    elif mode in ("type", "size"):
        response = client.put(
            BASE, content="x" * (8193 if mode == "size" else 1), headers=headers
        )
        expected = 413 if mode == "size" else 415
    else:
        body = dict(BODY)
        if mode == "key":
            headers.pop("Idempotency-Key")
        elif mode == "extra":
            body["actor_id"] = "1"
        elif mode == "missing_version":
            body.pop("expected_version")
        else:
            body["start_date"] = "2026-2-01"
        response = client.put(BASE, json=body, headers=headers)
        expected = 422
    assert response.status_code == expected
    mocks[2].assert_not_called()


def test_poll_contract(
    client: TestClient, mocks: tuple[Mock, Mock, Mock, Mock]
) -> None:
    verify, _, _, lookup = mocks
    response = client.get(
        "/api/v1/operations/" + KEY, headers={"X-StockPilot-Activity": "user"}
    )
    assert response.status_code == 200
    assert response.json()["result"] == DTO
    assert response.json()["http_status"] == 200
    assert not verify.call_args.kwargs
    lookup.return_value = OperationStatus(uuid4(), "pending", None)
    response = client.get("/api/v1/operations/" + KEY)
    assert response.json()["result"] is None
    assert response.json()["http_status"] is None
    lookup.side_effect = ApiError("NOT_FOUND")
    assert client.get("/api/v1/operations/" + KEY).status_code == 404


def test_protected(client: TestClient, mocks: tuple[Mock, Mock, Mock, Mock]) -> None:
    mocks[0].side_effect = ApiError("UNAUTHENTICATED")
    assert client.get(BASE).status_code == 401
    assert client.put(BASE, json=BODY, headers=HEADERS).status_code == 401
    assert client.get("/api/v1/operations/" + KEY).status_code == 401
    for mock in mocks[1:]:
        mock.assert_not_called()


def test_failed_and_invalid_saved_result(
    client: TestClient, mocks: tuple[Mock, Mock, Mock, Mock]
) -> None:
    _, _, write, lookup = mocks
    failure = OperationResult(409, {"code": "INVALID_STATE", "secret": "private"})
    write.return_value = OperationOutcome(failure, True)
    response = client.put(BASE, json=BODY, headers=HEADERS)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"
    assert "private" not in response.text
    lookup.return_value = OperationStatus(uuid4(), "failed", failure)
    response = client.get("/api/v1/operations/" + KEY)
    assert response.json()["result"] == {"code": "INVALID_STATE"}
    lookup.return_value = OperationStatus(
        uuid4(), "success", OperationResult(200, {"secret": "private"})
    )
    response = client.get("/api/v1/operations/" + KEY)
    assert response.status_code == 500
    assert "private" not in response.text


def test_setup_openapi_contract(client: TestClient) -> None:
    put = client.get("/openapi.json").json()["paths"][BASE]["put"]
    assert {
        "name": "Idempotency-Key",
        "in": "header",
        "required": True,
        "schema": {"type": "string", "format": "uuid"},
    } in put["parameters"]
