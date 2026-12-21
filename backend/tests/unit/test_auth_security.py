from datetime import timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

import app.core.middleware as middleware
import app.modules.auth.router as routes
from app.api.errors import ApiError
from app.core.body_limit import AUTH_BODY_LIMIT
from app.core.time import utc_now
from app.infrastructure.rate_limit import Decision
from app.modules.auth.sessions import Identity, LoginResult

HEADERS = {"Origin": "http://localhost:3000", "X-StockPilot-CSRF": "1"}
PATH = "/api/v1/auth/login"


@pytest.mark.parametrize("declared", [True, False])
def test_auth_body_limit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, declared: bool
) -> None:
    secret = Mock()
    monkeypatch.setattr(routes, "login", secret)
    headers = dict(HEADERS)
    if declared:
        response = client.post(PATH, headers=headers, content=b"x" * 8193)
    else:
        response = client.post(
            PATH, headers=headers, content=iter([b"x" * 4096, b"x" * 4097])
        )
    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    secret.assert_not_called()


def test_body_boundary_and_declared_mismatch(client: TestClient) -> None:
    response = client.post(
        PATH,
        headers={**HEADERS, "Content-Type": "application/json"},
        content=b" " * AUTH_BODY_LIMIT,
    )
    assert response.status_code == 400
    response = client.post(
        PATH, headers={**HEADERS, "Content-Length": "1"}, content=b"{}"
    )
    assert response.status_code == 400
    assert response.json()["code"] == "MALFORMED_REQUEST"


@pytest.mark.parametrize(
    "media_headers",
    [
        [],
        [("Content-Type", "text/plain")],
        [("Content-Type", "application/x-www-form-urlencoded")],
        [
            ("Content-Type", "application/json"),
            ("Content-Type", "text/plain"),
        ],
    ],
)
def test_login_rejects_unsupported_media_type(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    media_headers: list[tuple[str, str]],
) -> None:
    login = Mock()
    monkeypatch.setattr(routes, "login", login)
    response = client.post(
        PATH,
        headers=[*HEADERS.items(), *media_headers],
        content=b"{}",
    )
    assert response.status_code == 415
    assert response.json()["code"] == "UNSUPPORTED_MEDIA_TYPE"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    login.assert_not_called()


def test_login_accepts_json_with_charset(client: TestClient) -> None:
    response = client.post(
        PATH,
        headers={**HEADERS, "Content-Type": "application/json; charset=utf-8"},
        content=b"{}",
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_auth_logs_and_untrusted_forwarding(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger = Mock()
    monkeypatch.setattr(middleware, "log_security", logger)
    limiter = Mock(return_value=Decision(True, 200))
    monkeypatch.setattr(routes, "check_rate_limit", limiter)
    monkeypatch.setattr(routes, "_engine", Mock())
    identity = Identity(7, 9, "fixture@example.invalid")
    login = Mock(
        return_value=LoginResult(identity, "A" * 43, utc_now() + timedelta(hours=12))
    )
    monkeypatch.setattr(routes, "login", login)
    response = client.post(
        PATH,
        headers={**HEADERS, "X-Forwarded-For": "192.0.2.4"},
        json={"email": identity.email, "password": "fixture passphrase"},
    )
    assert response.status_code == 200
    assert limiter.call_args.args[2][0].subject != "192.0.2.4"
    assert logger.call_args.args[:3] == (
        "auth_login",
        response.headers["x-request-id"],
        "success",
    )
    assert logger.call_args.kwargs == {"status": 200, "account_id": 7}
    login.side_effect = ApiError("UNAUTHENTICATED")
    response = client.post(
        PATH,
        headers=HEADERS,
        json={"email": identity.email, "password": "fixture passphrase"},
    )
    assert response.status_code == 401
    assert logger.call_args.args[2] == "error"
    assert logger.call_args.kwargs["account_id"] is None
    assert identity.email not in str(logger.call_args_list)
    assert "fixture passphrase" not in str(logger.call_args_list)
    assert "A" * 43 not in str(logger.call_args_list)
    assert client.post(PATH).status_code == 403
    assert logger.call_args.args[0] == "csrf_rejected"
