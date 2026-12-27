"""Real PostgreSQL/Redis setup API tests; never run against a development DB."""

import http.client
import json
import os
import secrets
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.api.errors import ApiError
from app.core.config import Settings
from app.core.time import utc_now
from app.infrastructure.database import build_engine, database_url, transaction
from app.main import create_app
from app.modules.auth.models import Account, AuthSession
from app.modules.auth.sessions import ABSOLUTE_AGE, Identity, token_digest
from app.modules.setup.schemas import SetupInput
from app.modules.setup.service import update_setup

BASE = "/api/v1/setup"
COOKIE = "stockpilot_session_dev"


@pytest.fixture
def db() -> Iterator[Engine]:
    if os.getenv("STOCKPILOT_DB_TEST") != "1":
        pytest.skip("Explicit database test opt-in required")
    url = database_url(Settings(_env_file=None, app_env="test"))
    assert url is not None and url.database == "stockpilot_test"
    engine = build_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def setup_probe(db: Engine) -> Iterator[tuple[Identity, str, str]]:
    with transaction(db) as session:
        original = (
            session.execute(
                text(
                    "SELECT start_date, version, updated_at, updated_by "
                    "FROM store_settings WHERE id = 1"
                )
            )
            .mappings()
            .one()
        )
        # Refuse to overwrite an existing configured test store.
        assert original["start_date"] is None and original["version"] == 1
        account = Account(
            email=f"setup-probe-{uuid4().hex}@example.invalid",
            password_hash="synthetic-placeholder",
        )
        session.add(account)
        session.flush()
        assert account.id is not None
        account_id = account.id
        email = account.email
        now = utc_now()
        tokens = [secrets.token_urlsafe(32), secrets.token_urlsafe(32)]
        rows = []
        for token in tokens:
            digest = token_digest(token)
            assert digest is not None
            row = AuthSession(
                account_id=account_id,
                token_digest=digest,
                created_at=now,
                last_activity_at=now,
                absolute_expires_at=now + ABSOLUTE_AGE,
            )
            session.add(row)
            rows.append(row)
        session.flush()
        assert rows[0].id is not None
        identity = Identity(account_id, rows[0].id, email)
    try:
        yield identity, tokens[0], tokens[1]
    finally:
        # Test-only restoration with an explicit test DB guard above.
        # Keep immutable operation history on the disabled synthetic account.
        with transaction(db) as session:
            session.execute(
                text(
                    "UPDATE store_settings SET start_date=:start_date, "
                    "version=:version, updated_at=:updated_at, "
                    "updated_by=:updated_by WHERE id=1"
                ),
                dict(original),
            )
            session.execute(
                text("UPDATE accounts SET is_active=false WHERE id=:id"),
                {"id": account_id},
            )
            session.execute(
                text("DELETE FROM sessions WHERE account_id=:id"),
                {"id": account_id},
            )


def test_setup_http(db: Engine, setup_probe: tuple[Identity, str, str]) -> None:
    if os.getenv("STOCKPILOT_REDIS_TEST") != "1":
        pytest.skip("Explicit Redis test opt-in required")
    identity, token, other_token = setup_probe
    settings = Settings(_env_file=None, app_env="test")
    headers = {
        "Origin": settings.app_origin,
        "X-StockPilot-CSRF": "1",
        "Idempotency-Key": str(uuid4()),
    }
    payload = {"start_date": "2026-01-01", "expected_version": None}
    url = "/api/v1/operations/" + headers["Idempotency-Key"]
    with TestClient(create_app(settings)) as client:
        client.cookies.set(COOKIE, token)
        initial = client.get(BASE)
        assert initial.status_code == 200
        assert initial.json() == {
            "start_date": None,
            "version": None,
            "status": "unset",
            "active_count": 0,
            "initialized_count": 0,
            "uninitialized_count": 0,
            "can_change_start_date": True,
        }
        first = client.put(BASE, json=payload, headers=headers)
        assert first.status_code == 200
        assert first.json()["version"] == "2"
        assert first.json()["status"] == "in_progress"
        assert client.get(BASE).json() == first.json()
        replay = client.put(BASE, json=payload, headers=headers)
        assert replay.json() == first.json()
        assert replay.headers["x-request-id"] != first.headers["x-request-id"]
        mismatch = client.put(
            BASE, json={**payload, "start_date": "2026-01-02"}, headers=headers
        )
        assert mismatch.json()["code"] == "IDEMPOTENCY_MISMATCH"
        new_headers = {**headers, "Idempotency-Key": str(uuid4())}
        conflict = client.put(BASE, json=payload, headers=new_headers)
        assert conflict.json()["code"] == "VERSION_CONFLICT"
        missing = client.get("/api/v1/operations/" + new_headers["Idempotency-Key"])
        assert missing.status_code == 404
        future_headers = {**headers, "Idempotency-Key": str(uuid4())}
        future = client.put(
            BASE,
            json={"start_date": "9999-12-31", "expected_version": "2"},
            headers=future_headers,
        )
        assert future.status_code == 422
        assert client.get(BASE).json() == first.json()
        assert (
            client.get(
                "/api/v1/operations/" + future_headers["Idempotency-Key"]
            ).status_code
            == 404
        )
        changed = client.put(
            BASE,
            json={"start_date": "2026-01-02", "expected_version": "2"},
            headers=new_headers,
        )
        assert changed.status_code == 200 and changed.json()["version"] == "3"
        assert client.put(BASE, json=payload, headers=headers).json() == first.json()
        with transaction(db) as session:
            before = session.execute(
                text("SELECT last_activity_at FROM sessions WHERE id=:id"),
                {"id": identity.session_id},
            ).scalar_one()
        polled = client.get(url, headers={"X-StockPilot-Activity": "user"})
        assert polled.status_code == 200
        assert polled.json() == {
            "request_key": headers["Idempotency-Key"],
            "status": "success",
            "http_status": 200,
            "result": first.json(),
        }
        with transaction(db) as session:
            after = session.execute(
                text("SELECT last_activity_at FROM sessions WHERE id=:id"),
                {"id": identity.session_id},
            ).scalar_one()
        assert after == before
        if settings.app_runtime == "compose":
            # Exercise Next.js -> actual backend with the same cookie/key.
            connection = http.client.HTTPConnection("web", 3000, timeout=20)
            try:
                connection.request(
                    "PUT",
                    BASE,
                    json.dumps(payload),
                    {
                        **headers,
                        "Content-Type": "application/json",
                        "Cookie": f"{COOKIE}={token}",
                    },
                )
                upstream = connection.getresponse()
                assert upstream.status == 200
                assert json.loads(upstream.read()) == first.json()
                connection.request("GET", url, headers={"Cookie": f"{COOKIE}={token}"})
                upstream = connection.getresponse()
                assert upstream.status == 200
                assert json.loads(upstream.read()) == polled.json()
            finally:
                connection.close()
        client.cookies.set(COOKIE, other_token)
        assert client.get(url).status_code == 404
        assert client.put(BASE, json=payload, headers=headers).status_code == 404
        assert client.get(BASE).json() == changed.json()
        # Reuse the original token after server-side logout rather than relying
        # only on the browser clearing its cookie.
        client.cookies.set(COOKIE, token)
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
        client.cookies.clear()
        client.cookies.set(COOKIE, token)
        for rejected in (
            client.get(url),
            client.put(BASE, json=payload, headers=headers),
        ):
            assert rejected.status_code == 401
            assert rejected.json()["code"] == "UNAUTHENTICATED"
        client.cookies.clear()
        assert client.get(BASE).status_code == 401
        client.cookies.set(COOKIE, other_token)
        assert client.get(BASE).json() == changed.json()


def test_parallel_setup(db: Engine, setup_probe: tuple[Identity, str, str]) -> None:
    identity, _, _ = setup_probe
    body = SetupInput.model_validate(
        {"start_date": "2026-01-01", "expected_version": None}
    )

    def attempt() -> str:
        try:
            outcome = update_setup(db, identity, uuid4(), body)
            return str(outcome.result.body["version"])
        except ApiError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(attempt) for _ in range(2)]
        assert sorted(job.result(timeout=15) for job in jobs) == [
            "2",
            "VERSION_CONFLICT",
        ]
