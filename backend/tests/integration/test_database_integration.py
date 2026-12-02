import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, text

from app.core.config import Settings
from app.infrastructure.database import (
    build_engine,
    database_ready,
    database_url,
    operation_lock,
    transaction,
)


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
