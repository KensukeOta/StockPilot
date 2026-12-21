from datetime import timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

import app.modules.auth.router as routes
from app.api.errors import ApiError
from app.core.config import Settings
from app.core.time import utc_now
from app.infrastructure.rate_limit import Decision
from app.modules.auth.sessions import Identity, LoginResult

BASE = "/api/v1/auth"
HEADERS = {"Origin": "http://localhost:3000", "X-StockPilot-CSRF": "1"}
BODY = {"email": " Test@Example.INVALID ", "password": "synthetic passphrase"}
TOKEN = "A" * 43


def setup_auth(monkeypatch: pytest.MonkeyPatch) -> Mock:
    decision = Mock(return_value=Decision(True, 200))
    monkeypatch.setattr(routes, "check_rate_limit", decision)
    monkeypatch.setattr(routes, "_engine", Mock(return_value=Mock(spec=Engine)))
    return decision


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "http://localhost:3000"},
        {"X-StockPilot-CSRF": "1"},
        {"Origin": "null", "X-StockPilot-CSRF": "1"},
        {"Origin": "http://evil.invalid", "X-StockPilot-CSRF": "1"},
        {"Origin": "http://localhost:3000", "X-StockPilot-CSRF": "0"},
    ],
)
def test_csrf_before_body_and_db(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, headers: dict[str, str]
) -> None:
    limiter = setup_auth(monkeypatch)
    response = client.post(BASE + "/login", headers=headers, content="{")
    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_REJECTED"
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert client.post(BASE + "/logout", headers=headers).status_code == 403
    limiter.assert_not_called()


def test_auth_api_cookie_and_no_idle_extension(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    limiter = setup_auth(monkeypatch)
    identity = Identity(9, 17, "test@example.invalid")
    login = Mock(
        return_value=LoginResult(identity, TOKEN, utc_now() + timedelta(hours=12))
    )
    verify = Mock(return_value=identity)
    revoke = Mock()
    monkeypatch.setattr(routes, "login", login)
    monkeypatch.setattr(routes, "authenticate", verify)
    monkeypatch.setattr(routes, "logout", revoke)

    response = client.post(BASE + "/login", headers=HEADERS, json=BODY)
    assert response.status_code == 200
    assert response.json() == {"id": "9", "email": "test@example.invalid"}
    assert TOKEN not in response.text
    assert response.cookies.get("stockpilot_session_dev") == TOKEN
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
    assert "domain=" not in cookie and "secure" not in cookie
    assert login.call_args.args[1:3] == ("test@example.invalid", BODY["password"])
    rules = limiter.call_args.args[2]
    assert [(rule.scope, rule.limit, rule.window_seconds) for rule in rules] == [
        ("login-source", 30, 300),
        ("login-email", 10, 300),
    ]
    assert (
        client.get(BASE + "/session", headers={"X-StockPilot-Activity": "user"}).json()
        == response.json()
    )
    assert verify.call_args.kwargs == {}
    assert verify.call_args.args[1] is not None
    response = client.post(BASE + "/logout", headers=HEADERS)
    assert response.status_code == 204 and not response.content
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert "httponly" in response.headers["set-cookie"].lower()
    revoke.assert_called_once()
    assert client.cookies.get("stockpilot_session_dev") is None


@pytest.mark.parametrize("decision", [Decision(False, 503), Decision(False, 429, 7)])
def test_rate_limit_before_hash(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    decision: Decision,
) -> None:
    limiter = setup_auth(monkeypatch)
    limiter.return_value = decision
    login = Mock()
    monkeypatch.setattr(routes, "login", login)
    response = client.post(BASE + "/login", headers=HEADERS, json=BODY)
    assert response.status_code == decision.status
    if decision.retry_after is not None:
        assert response.headers["retry-after"] == str(decision.retry_after)
    login.assert_not_called()
    assert "set-cookie" not in response.headers


def test_logout_failure_does_not_clear_cookie(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setup_auth(monkeypatch)
    monkeypatch.setattr(
        routes, "logout", Mock(side_effect=ApiError("SERVICE_UNAVAILABLE"))
    )
    response = client.post(BASE + "/logout", headers=HEADERS)
    assert response.status_code == 503
    assert "set-cookie" not in response.headers


def test_invalid_input_and_generic_auth_failure(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setup_auth(monkeypatch)
    login = Mock(side_effect=ApiError("UNAUTHENTICATED"))
    monkeypatch.setattr(routes, "login", login)
    response = client.post(
        BASE + "/login", headers=HEADERS, json={**BODY, "extra": True}
    )
    assert response.status_code == 422
    login.assert_not_called()
    response = client.post(BASE + "/login", headers=HEADERS, json=BODY)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"
    assert BODY["password"] not in response.text
    assert "set-cookie" not in response.headers


def test_cookie_policy_https() -> None:
    policy = routes.cookie_policy(
        Settings(_env_file=None, app_env="test", app_origin="https://localhost")
    )
    assert policy.secure
    assert policy.name == "__Host-stockpilot_session"
