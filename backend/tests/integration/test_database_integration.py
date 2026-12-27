import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.api.errors import ApiError
from app.core.config import Settings
from app.infrastructure.database import (
    build_engine,
    database_ready,
    database_url,
    operation_lock,
    read_transaction,
    transaction,
)
from app.modules.auth import sessions as auth_sessions
from app.modules.auth.accounts import change_account, create_account
from app.modules.auth.models import Account, AuthSession
from app.modules.auth.passwords import HASHER, verify_password
from app.modules.operations.models import SETUP_OPERATION, Operation
from app.modules.setup.models import StoreSettings


@pytest.fixture
def db() -> Iterator[Engine]:
    if os.getenv("STOCKPILOT_DB_TEST") != "1":
        pytest.skip("Explicit database test opt-in required")
    settings = Settings(_env_file=None, app_env="test")
    url = database_url(settings)
    assert url is not None
    engine = build_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


def test_schema(db: Engine) -> None:
    assert database_ready(db)
    with db.connect() as connection:
        assert connection.execute(text("SELECT current_database()")).scalar_one() == (
            "stockpilot_test"
        )
        assert connection.execute(text("SHOW transaction_isolation")).scalar_one() == (
            "read committed"
        )


def test_transaction(db: Engine) -> None:
    # Temporary table stays on this physical connection and never enters schema.
    with db.connect() as connection:
        connection.execute(text("CREATE TEMP TABLE sp_probe (n int)"))
        connection.commit()
        try:
            with connection.begin():
                connection.execute(text("INSERT INTO sp_probe VALUES (1)"))
            with pytest.raises(RuntimeError), connection.begin():
                connection.execute(text("INSERT INTO sp_probe VALUES (2)"))
                connection.execute(text("INSERT INTO sp_probe VALUES (3)"))
                raise RuntimeError("rollback probe")
            assert (
                connection.execute(text("SELECT sum(n) FROM sp_probe")).scalar_one()
                == 1
            )
        finally:
            connection.rollback()
            connection.execute(text("DROP TABLE sp_probe"))
            connection.commit()
    with transaction(db) as session:
        assert session.execute(text("SELECT 1")).scalar_one() == 1


def test_repeatable_read(db: Engine) -> None:
    with db.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        assert conn.execute(text("SHOW transaction_isolation")).scalar_one() == (
            "repeatable read"
        )


def test_lock(db: Engine) -> None:
    dedicated = build_engine(db.url, dedicated=True)
    try:
        with pytest.raises(RuntimeError), operation_lock(dedicated, 731003002) as held:
            assert held
            with operation_lock(dedicated, 731003002) as other:
                assert not other
            with operation_lock(dedicated, 731003003) as different:
                assert different
            raise RuntimeError("release probe")
        with operation_lock(dedicated, 731003002) as held:
            assert held
        with pytest.raises(ValueError), operation_lock(db, 731003002):
            pass
    finally:
        dedicated.dispose()


def test_session_lock_lifetime(db: Engine) -> None:
    dedicated = build_engine(db.url, dedicated=True)
    try:
        with dedicated.connect() as a, dedicated.connect() as b:
            pid = a.execute(text("SELECT pg_backend_pid()")).scalar_one()
            a.execute(text("SELECT pg_advisory_lock(731003004)"))
            a.commit()
            a.execute(text("SELECT 1"))
            a.rollback()
            assert a.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid
            assert not b.execute(
                text("SELECT pg_try_advisory_lock(731003004)")
            ).scalar_one()
            assert a.execute(text("SELECT pg_advisory_unlock(731003004)")).scalar_one()
            a.commit()
            assert b.execute(
                text("SELECT pg_try_advisory_lock(731003004)")
            ).scalar_one()
    finally:
        dedicated.dispose()


def test_read_transaction(db: Engine) -> None:
    with read_transaction(db) as session:
        assert session.execute(text("SHOW transaction_isolation")).scalar_one() == (
            "repeatable read"
        )
        assert session.execute(text("SHOW transaction_read_only")).scalar_one() == "on"
        assert session.execute(text("SELECT 1")).scalar_one() == 1
    with transaction(db) as session:
        assert session.execute(text("SHOW transaction_read_only")).scalar_one() == "off"
        assert session.execute(text("SHOW transaction_isolation")).scalar_one() == (
            "read committed"
        )


def test_read_transaction_rejects_write(db: Engine) -> None:
    with pytest.raises(DBAPIError) as error, read_transaction(db) as session:
        session.execute(text("CREATE TABLE sp_readonly_probe (n int)"))
    assert getattr(error.value.orig, "sqlstate", None) == "25006"
    with transaction(db) as session:
        assert session.execute(text("SHOW transaction_read_only")).scalar_one() == "off"


def test_auth_schema_and_permissions(db: Engine) -> None:
    with db.connect() as connection:
        for table in ("accounts", "sessions"):
            row = connection.execute(
                text(
                    "SELECT is_identity, identity_generation "
                    "FROM information_schema.columns "
                    "WHERE table_schema = 'public' "
                    "AND table_name = :table AND column_name = 'id'"
                ),
                {"table": table},
            ).one()
            assert tuple(row) == ("YES", "ALWAYS")

        assert not connection.execute(
            text("SELECT has_table_privilege(current_user, 'accounts', 'DELETE')")
        ).scalar_one()
        for table in ("accounts", "sessions"):
            for privilege in ("SELECT", "INSERT", "UPDATE"):
                assert connection.execute(
                    text(
                        "SELECT has_table_privilege(current_user, :table, :privilege)"
                    ),
                    {"table": table, "privilege": privilege},
                ).scalar_one()
        assert connection.execute(
            text("SELECT has_table_privilege(current_user, 'sessions', 'DELETE')")
        ).scalar_one()


def test_auth_model_round_trip(db: Engine) -> None:
    class RollbackProbe(Exception):
        pass

    email = f"probe-{uuid4().hex}@example.invalid"
    start = datetime.now(UTC)
    with pytest.raises(RollbackProbe), transaction(db) as session:
        account = Account(email=email, password_hash="synthetic-hash-placeholder")
        session.add(account)
        session.flush()
        session.refresh(account)
        assert account.id is not None
        assert account.version == 1
        assert account.is_active
        assert account.created_at is not None
        assert account.created_at.tzinfo is not None
        assert account.updated_at == account.created_at
        assert account.credentials_changed_at == account.created_at

        auth_session = AuthSession(
            account_id=account.id,
            token_digest=uuid4().bytes + uuid4().bytes,
            created_at=start,
            last_activity_at=start,
            absolute_expires_at=start + timedelta(hours=12),
        )
        session.add(auth_session)
        session.flush()
        session.refresh(auth_session)
        assert auth_session.id is not None
        assert auth_session.revoked_at is None
        assert len(auth_session.token_digest) == 32
        assert account.password_hash not in repr(account)
        assert "token_digest=" not in repr(auth_session)
        raise RollbackProbe

    with db.connect() as connection:
        assert (
            connection.execute(
                text("SELECT count(*) FROM accounts WHERE email = :email"),
                {"email": email},
            ).scalar_one()
            == 0
        )


def test_auth_database_constraints(db: Engine) -> None:
    email = f"probe-{uuid4().hex}@example.invalid"
    with db.connect() as connection, connection.begin() as outer:
        try:
            account_id = connection.execute(
                text(
                    "INSERT INTO accounts (email, password_hash) "
                    "VALUES (:email, 'synthetic-hash-placeholder') RETURNING id"
                ),
                {"email": email},
            ).scalar_one()
            digest = uuid4().bytes + uuid4().bytes
            session_id = connection.execute(
                text(
                    "INSERT INTO sessions (account_id, token_digest, created_at, "
                    "last_activity_at, absolute_expires_at) "
                    "VALUES (:account_id, :digest, now(), now(), "
                    "now() + INTERVAL '12 hours') RETURNING id"
                ),
                {"account_id": account_id, "digest": digest},
            ).scalar_one()
            cases = [
                (
                    "UPDATE accounts SET email = '' WHERE id = :account_id",
                    "ck_accounts_email_nonempty",
                ),
                (
                    "UPDATE accounts SET password_hash = '' WHERE id = :account_id",
                    "ck_accounts_password_hash_nonempty",
                ),
                (
                    "UPDATE accounts SET version = 0 WHERE id = :account_id",
                    "ck_accounts_version",
                ),
                (
                    "INSERT INTO accounts (email, password_hash) "
                    "VALUES (:email, 'synthetic-hash-placeholder')",
                    "uq_accounts_email",
                ),
                (
                    "UPDATE sessions SET account_id = -1 WHERE id = :session_id",
                    "fk_sessions_account_id",
                ),
                (
                    "UPDATE sessions SET token_digest = "
                    "decode('00', 'hex') WHERE id = :session_id",
                    "ck_sessions_digest_length",
                ),
                (
                    "UPDATE sessions SET absolute_expires_at = "
                    "created_at + INTERVAL '13 hours' WHERE id = :session_id",
                    "ck_sessions_absolute_expiry",
                ),
                (
                    "UPDATE sessions SET last_activity_at = "
                    "absolute_expires_at WHERE id = :session_id",
                    "ck_sessions_activity",
                ),
                (
                    "UPDATE sessions SET revoked_at = "
                    "created_at - INTERVAL '1 second' WHERE id = :session_id",
                    "ck_sessions_revoked_at",
                ),
                (
                    "INSERT INTO sessions (account_id, token_digest, created_at, "
                    "last_activity_at, absolute_expires_at) "
                    "VALUES (:account_id, :digest, now(), now(), "
                    "now() + INTERVAL '12 hours')",
                    "uq_sessions_token_digest",
                ),
            ]
            for statement, constraint in cases:
                with pytest.raises(IntegrityError) as error, connection.begin_nested():
                    connection.execute(
                        text(statement),
                        {
                            "account_id": account_id,
                            "session_id": session_id,
                            "email": email,
                            "digest": digest,
                        },
                    )
                assert (
                    getattr(
                        getattr(error.value.orig, "diag", None), "constraint_name", None
                    )
                    == constraint
                )
        finally:
            outer.rollback()


def test_account_operations(db: Engine) -> None:
    email = f"{uuid4().hex}@example.com"
    weak = {"passwordpassword"}
    account_id = create_account(db, email, "a long test passphrase", weak)
    with pytest.raises(ValueError):
        create_account(db, email.upper(), "a long test passphrase", weak)
    now = datetime.now(UTC)
    with transaction(db) as session:
        session.add(
            AuthSession(
                account_id=account_id,
                token_digest=uuid4().bytes + uuid4().bytes,
                created_at=now,
                last_activity_at=now,
                absolute_expires_at=now + timedelta(hours=12),
            )
        )
    change_account(db, email, "password", password="another test passphrase", weak=weak)
    change_account(db, email, "disable")
    change_account(db, email, "enable")
    with transaction(db) as session:
        account = session.get(Account, account_id)
        assert account is not None and account.is_active and account.version == 4
        assert verify_password(account.password_hash, "another test passphrase")
        assert (
            session.execute(
                text(
                    "SELECT count(*) FROM sessions "
                    "WHERE account_id = :id AND revoked_at IS NULL"
                ),
                {"id": account_id},
            ).scalar_one()
            == 0
        )


@contextmanager
def _auth_probe(db: Engine) -> Iterator[tuple[int, str, str]]:
    email = f"{uuid4().hex}@example.invalid"
    password = "synthetic long passphrase"
    account_id = create_account(db, email, password, {"passwordpassword"})
    try:
        yield account_id, email, password
    finally:
        # No application-role account deletion. Leave only disabled synthetic accounts.
        change_account(db, email, "disable")
        with transaction(db) as session:
            session.execute(
                text("DELETE FROM sessions WHERE account_id = :id"), {"id": account_id}
            )


def test_auth_login_rotation_logout(db: Engine) -> None:
    with _auth_probe(db) as a, _auth_probe(db) as b:
        first = auth_sessions.login(db, a[1], a[2], None)
        first_digest = auth_sessions.token_digest(first.token)
        assert first_digest is not None
        assert auth_sessions.authenticate(db, first_digest) == first.identity
        second = auth_sessions.login(db, b[1], b[2], first_digest)
        second_digest = auth_sessions.token_digest(second.token)
        assert second_digest is not None and second_digest != first_digest
        assert second.identity.account_id == b[0]
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.authenticate(db, first_digest)
        auth_sessions.logout(db, second_digest)
        auth_sessions.logout(db, second_digest)
        auth_sessions.logout(db, None)
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.authenticate(db, second_digest)


def test_auth_invalid_credentials(db: Engine) -> None:
    with _auth_probe(db) as probe:
        for email, password in (
            (f"{uuid4().hex}@example.invalid", probe[2]),
            (probe[1], "incorrect"),
        ):
            with pytest.raises(ApiError, match="UNAUTHENTICATED"):
                auth_sessions.login(db, email, password, None)
        change_account(db, probe[1], "disable")
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.login(db, probe[1], probe[2], None)


def test_auth_idle_and_absolute_boundaries(
    db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = datetime.now(UTC)
    monkeypatch.setattr(auth_sessions, "utc_now", lambda: start)
    with _auth_probe(db) as probe:
        first = auth_sessions.login(db, probe[1], probe[2], None)
        digest = auth_sessions.token_digest(first.token)
        assert digest is not None
        monkeypatch.setattr(
            auth_sessions, "utc_now", lambda: start + timedelta(minutes=29)
        )
        assert auth_sessions.authenticate(db, digest) == first.identity
        monkeypatch.setattr(
            auth_sessions, "utc_now", lambda: start + auth_sessions.IDLE_AGE
        )
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.authenticate(db, digest, extend_idle=True)

        monkeypatch.setattr(auth_sessions, "utc_now", lambda: start)
        second = auth_sessions.login(db, probe[1], probe[2], None)
        digest2 = auth_sessions.token_digest(second.token)
        assert digest2 is not None
        monkeypatch.setattr(
            auth_sessions, "utc_now", lambda: start + timedelta(minutes=29)
        )
        auth_sessions.authenticate(db, digest2, extend_idle=True)
        monkeypatch.setattr(
            auth_sessions, "utc_now", lambda: start + timedelta(minutes=58)
        )
        assert auth_sessions.authenticate(db, digest2) == second.identity
        with transaction(db) as session:
            row = session.get(AuthSession, second.identity.session_id)
            assert row is not None
            row.last_activity_at = start + timedelta(hours=11, minutes=59)
        monkeypatch.setattr(
            auth_sessions, "utc_now", lambda: start + auth_sessions.ABSOLUTE_AGE
        )
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.authenticate(db, digest2, extend_idle=True)


def test_auth_credential_change_after_hash(
    db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    with _auth_probe(db) as probe:
        original = verify_password

        def verify_and_disable(encoded: str, password: str) -> bool:
            verified = original(encoded, password)
            change_account(db, probe[1], "disable")
            return verified

        monkeypatch.setattr(auth_sessions, "verify_password", verify_and_disable)
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            auth_sessions.login(db, probe[1], probe[2], None)
        with transaction(db) as session:
            count = session.execute(
                text("SELECT count(*) FROM sessions WHERE account_id = :id"),
                {"id": probe[0]},
            ).scalar_one()
            assert count == 0


def test_auth_hash_slots(db: Engine) -> None:
    # Nested attempts use independent physical connections, not one RLock.
    with auth_sessions.hash_slot(db), auth_sessions.hash_slot(db):
        with pytest.raises(ApiError, match="RATE_LIMITED"), auth_sessions.hash_slot(db):
            pytest.fail("Third hash slot unexpectedly admitted")
    with auth_sessions.hash_slot(db):
        pass


def test_auth_parameter_rehash(db: Engine) -> None:
    from argon2 import PasswordHasher

    with _auth_probe(db) as probe:
        legacy = PasswordHasher(
            time_cost=1, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16
        ).hash(probe[2])
        with transaction(db) as session:
            account = session.get(Account, probe[0])
            assert account is not None
            account.password_hash = legacy
            changed = account.credentials_changed_at
            version = account.version
        auth_sessions.login(db, probe[1], probe[2], None)
        with transaction(db) as session:
            account = session.get(Account, probe[0])
            assert account is not None
            assert account.password_hash != legacy
            assert account.credentials_changed_at == changed
            assert account.version == version
            assert not HASHER.check_needs_rehash(account.password_hash)


def test_auth_cleanup_batch(db: Engine) -> None:
    from app.modules.auth.maintenance import cleanup_batch

    with _auth_probe(db) as probe:
        now = datetime.now(UTC)
        ids: list[int] = []
        with transaction(db) as session:
            for age in (timedelta(days=31), timedelta(days=28), timedelta(0)):
                created = now - age
                row = AuthSession(
                    account_id=probe[0],
                    token_digest=uuid4().bytes + uuid4().bytes,
                    created_at=created,
                    last_activity_at=created,
                    absolute_expires_at=created + timedelta(hours=12),
                )
                session.add(row)
                session.flush()
                assert row.id is not None
                ids.append(row.id)
        assert cleanup_batch(db, limit=1000) >= 1
        with transaction(db) as session:
            assert session.get(AuthSession, ids[0]) is None
            assert session.get(AuthSession, ids[1]) is not None
            assert session.get(AuthSession, ids[2]) is not None


def test_auth_api_real_services(db: Engine) -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    if os.getenv("STOCKPILOT_REDIS_TEST") != "1":
        pytest.skip("Explicit Redis test opt-in required")
    settings = Settings(_env_file=None, app_env="test")
    headers = {"Origin": settings.app_origin, "X-StockPilot-CSRF": "1"}
    with _auth_probe(db) as probe, TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": probe[1], "password": probe[2]},
        )
        assert response.status_code == 200
        assert response.json() == {"id": str(probe[0]), "email": probe[1]}
        assert client.get("/api/v1/auth/session").json() == response.json()
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
        assert client.get("/api/v1/auth/session").status_code == 401


def test_auth_hash_slots_across_processes(db: Engine) -> None:
    import subprocess
    import sys

    source = """
from app.api.errors import ApiError
from app.core.config import Settings
from app.infrastructure.database import build_engine, database_url
from app.modules.auth.sessions import hash_slot

url = database_url(Settings(_env_file=None, app_env="test"))
assert url is not None
engine = build_engine(url)
try:
    with hash_slot(engine):
        pass
except ApiError as exc:
    if exc.code == "RATE_LIMITED":
        raise SystemExit(42) from None
    raise
finally:
    engine.dispose()
"""
    command = [sys.executable, "-c", source]
    with auth_sessions.hash_slot(db), auth_sessions.hash_slot(db):
        assert subprocess.run(command, timeout=20, check=False).returncode == 42
    assert subprocess.run(command, timeout=20, check=False).returncode == 0


def test_auth_concurrent_credential_change(
    db: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    hashed = Event()
    release = Event()

    def paused_verify(encoded: str, password: str) -> bool:
        result = verify_password(encoded, password)
        hashed.set()
        if not release.wait(10):
            raise RuntimeError("Race probe timeout")
        return result

    with _auth_probe(db) as probe, ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(auth_sessions, "verify_password", paused_verify)
        future = pool.submit(auth_sessions.login, db, probe[1], probe[2], None)
        try:
            assert hashed.wait(10)
            change_account(db, probe[1], "disable")
        finally:
            release.set()
        with pytest.raises(ApiError, match="UNAUTHENTICATED"):
            future.result(timeout=10)
        with transaction(db) as session:
            count = session.execute(
                text("SELECT count(*) FROM sessions WHERE account_id = :id"),
                {"id": probe[0]},
            ).scalar_one()
            assert count == 0


def test_auth_proxy_real_services(db: Engine) -> None:
    import http.client
    import json
    from http.cookies import SimpleCookie

    settings = Settings(_env_file=None, app_env="test")
    if (
        settings.app_runtime != "compose"
        or settings.app_origin != "http://localhost:3100"
        or os.getenv("STOCKPILOT_REDIS_TEST") != "1"
    ):
        pytest.skip("Dedicated Compose test environment required")

    with _auth_probe(db) as probe:
        connection = http.client.HTTPConnection("web", 3000, timeout=15)
        body = json.dumps({"email": probe[1], "password": probe[2]})
        headers = {
            "Origin": settings.app_origin,
            "X-StockPilot-CSRF": "1",
            "Content-Type": "application/json",
        }
        public = {"id": str(probe[0]), "email": probe[1]}
        name = "stockpilot_session_dev"
        try:
            connection.request("POST", "/api/v1/auth/login", body, headers)
            response = connection.getresponse()
            assert response.status == 200
            assert json.loads(response.read()) == public
            first: SimpleCookie = SimpleCookie()
            first.load(response.getheader("Set-Cookie", ""))
            assert name in first
            assert first[name]["httponly"]
            assert first[name]["samesite"].lower() == "lax"
            assert first[name]["path"] == "/"
            assert not first[name]["domain"]
            assert response.getheader("Cache-Control") == "no-store"
            old = name + "=" + first[name].value
            connection.request("GET", "/api/v1/auth/session", headers={"Cookie": old})
            response = connection.getresponse()
            assert response.status == 200
            assert json.loads(response.read()) == public

            connection.request(
                "POST", "/api/v1/auth/login", body, {**headers, "Cookie": old}
            )
            response = connection.getresponse()
            assert response.status == 200
            assert json.loads(response.read()) == public
            second: SimpleCookie = SimpleCookie()
            second.load(response.getheader("Set-Cookie", ""))
            assert name in second
            assert second[name].value != first[name].value
            current = name + "=" + second[name].value
            connection.request("GET", "/api/v1/auth/session", headers={"Cookie": old})
            response = connection.getresponse()
            assert response.status == 401
            response.read()
            connection.request(
                "POST", "/api/v1/auth/logout", headers={**headers, "Cookie": current}
            )
            response = connection.getresponse()
            assert response.status == 204
            assert response.read() == b""
            removed: SimpleCookie = SimpleCookie()
            removed.load(response.getheader("Set-Cookie", ""))
            assert name in removed and removed[name]["max-age"] == "0"
            connection.request(
                "GET", "/api/v1/auth/session", headers={"Cookie": current}
            )
            response = connection.getresponse()
            assert response.status == 401
            response.read()
        finally:
            connection.close()


def test_setup_operation_schema_and_permissions(db: Engine) -> None:
    with db.connect() as connection:
        assert connection.execute(
            text("SELECT id FROM store_settings ORDER BY id")
        ).scalars().all() == [1]
        for table, expected in (("store_settings", "NO"), ("operations", "YES")):
            assert (
                connection.execute(
                    text(
                        "SELECT is_identity FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND table_name = :table "
                        "AND column_name = 'id'"
                    ),
                    {"table": table},
                ).scalar_one()
                == expected
            )
            assert connection.execute(
                text("SELECT has_table_privilege(current_user, :table, 'SELECT')"),
                {"table": table},
            ).scalar_one()
            for privilege in ("DELETE", "TRUNCATE"):
                assert not connection.execute(
                    text(
                        "SELECT has_table_privilege(current_user, :table, :privilege)"
                    ),
                    {"table": table, "privilege": privilege},
                ).scalar_one()
        for table, allowed, denied in (
            (
                "store_settings",
                ("start_date", "updated_at", "updated_by", "version"),
                ("id", "created_at"),
            ),
            (
                "operations",
                ("status", "result_data", "finished_at"),
                (
                    "id",
                    "account_id",
                    "request_key",
                    "operation_type",
                    "request_digest",
                    "created_at",
                    "owner_session_id",
                ),
            ),
        ):
            for column in allowed + denied:
                assert connection.execute(
                    text(
                        "SELECT has_column_privilege("
                        "current_user, :table, :column, 'UPDATE')"
                    ),
                    {"table": table, "column": column},
                ).scalar_one() == (column in allowed)
        assert not connection.execute(
            text("SELECT has_table_privilege(current_user, 'store_settings', 'INSERT')")
        ).scalar_one()
        assert connection.execute(
            text("SELECT has_table_privilege(current_user, 'operations', 'INSERT')")
        ).scalar_one()


def test_setup_operation_round_trip_and_constraints(db: Engine) -> None:
    class RollbackProbe(Exception):
        pass

    now = datetime.now(UTC)
    key = uuid4()
    email = f"setup-probe-{uuid4().hex}@example.invalid"
    snapshot_sql = text(
        "SELECT start_date, version, updated_by, updated_at "
        "FROM store_settings WHERE id = 1"
    )
    with db.connect() as connection:
        previous = connection.execute(snapshot_sql).one()
    with pytest.raises(RollbackProbe), transaction(db) as session:
        account = Account(email=email, password_hash="synthetic-placeholder")
        session.add(account)
        session.flush()
        assert account.id is not None

        settings = session.get(StoreSettings, 1)
        assert settings is not None
        settings.start_date = date(2026, 1, 1)
        settings.updated_by = account.id
        settings.updated_at = now
        settings.version += 1
        session.flush()
        session.refresh(settings)
        assert settings.start_date == date(2026, 1, 1)

        operation = Operation(
            account_id=account.id,
            request_key=key,
            operation_type=SETUP_OPERATION,
            request_digest=uuid4().bytes + uuid4().bytes,
            created_at=now,
            # No session FK by design; ownership survives session cleanup.
            owner_session_id=1,
        )
        session.add(operation)
        session.flush()
        session.refresh(operation)
        assert operation.id is not None
        assert operation.status == "pending"
        assert operation.result_data is None
        assert operation.finished_at is None
        params = {"id": operation.id}
        for sql, constraint in (
            (
                "UPDATE store_settings SET version = 0 WHERE id = 1",
                "ck_store_settings_version",
            ),
            (
                "UPDATE store_settings SET updated_by = NULL WHERE id = 1",
                "ck_store_settings_set_by",
            ),
            (
                "UPDATE store_settings SET start_date = 'infinity' WHERE id = 1",
                "ck_store_settings_finite_date",
            ),
            (
                "UPDATE store_settings SET updated_by = -1 WHERE id = 1",
                "fk_store_settings_updated_by",
            ),
            (
                "UPDATE operations SET status = 'success' WHERE id = :id",
                "ck_operations_result_state",
            ),
            (
                "UPDATE operations SET status = 'success', finished_at = created_at, "
                "result_data = '{}'::jsonb WHERE id = :id",
                "ck_operations_result_shape",
            ),
            (
                "UPDATE operations SET status = 'success', "
                "finished_at = created_at - INTERVAL '1 second', "
                "result_data = jsonb_build_object('http_status', 200, "
                "'body', '{}'::jsonb) "
                "WHERE id = :id",
                "ck_operations_finite_time",
            ),
            (
                "INSERT INTO operations (account_id, request_key, operation_type, "
                "request_digest, created_at, owner_session_id) SELECT account_id, "
                "request_key, operation_type, request_digest, created_at, "
                "owner_session_id FROM operations WHERE id = :id",
                "uq_operations_account_key",
            ),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(text(sql), params)
            assert (
                getattr(
                    getattr(error.value.orig, "diag", None), "constraint_name", None
                )
                == constraint
            )

        for operation_type, digest, owner_id, constraint in (
            ("unknown", b"x" * 32, 1, "ck_operations_type"),
            (SETUP_OPERATION, b"x", 1, "ck_operations_digest_length"),
            (SETUP_OPERATION, b"x" * 32, 0, "ck_operations_owner_session"),
        ):
            with pytest.raises(IntegrityError) as error, session.begin_nested():
                session.execute(
                    text(
                        "INSERT INTO operations (account_id, request_key, "
                        "operation_type, request_digest, created_at, "
                        "owner_session_id) VALUES "
                        "(:account, :key, :type, :digest, :now, :owner)"
                    ),
                    {
                        "account": account.id,
                        "key": uuid4(),
                        "type": operation_type,
                        "digest": digest,
                        "now": now,
                        "owner": owner_id,
                    },
                )
            assert (
                getattr(
                    getattr(error.value.orig, "diag", None), "constraint_name", None
                )
                == constraint
            )

        operation.status = "success"
        operation.finished_at = now
        operation.result_data = {"http_status": 200, "body": {"version": "2"}}
        session.flush()
        session.refresh(operation)
        assert operation.result_data == {"http_status": 200, "body": {"version": "2"}}
        raise RollbackProbe

    with transaction(db) as session:
        assert session.execute(snapshot_sql).one() == previous
        assert (
            session.execute(
                text("SELECT count(*) FROM operations WHERE request_key = :key"),
                {"key": key},
            ).scalar_one()
            == 0
        )
        assert (
            session.execute(
                text("SELECT count(*) FROM accounts WHERE email = :email"),
                {"email": email},
            ).scalar_one()
            == 0
        )
