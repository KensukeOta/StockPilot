import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.config import Settings
from app.infrastructure.database import (
    build_engine,
    database_ready,
    database_url,
    operation_lock,
    read_transaction,
    transaction,
)
from app.modules.auth.models import Account, AuthSession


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
    from app.modules.auth.accounts import change_account, create_account
    from app.modules.auth.passwords import verify_password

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
