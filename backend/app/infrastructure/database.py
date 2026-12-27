from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool
from sqlmodel import Session

from app.core.config import Settings

EXPECTED_SCHEMA_REVISION = "0003_setup_operations"


def database_url(settings: Settings, *, migration: bool = False) -> URL | None:
    secret = settings.migration_database_url if migration else settings.database_url
    if secret is None or not secret.get_secret_value():
        return None
    try:
        url = make_url(secret.get_secret_value())
        expected = (
            (15433, "stockpilot_test")
            if settings.app_env == "test"
            else (15432, "stockpilot_dev")
        )
        host = "127.0.0.1"
        if settings.app_runtime == "compose":
            host = "db-test" if settings.app_env == "test" else "db"
            expected = (5432, expected[1])
        if (
            url.drivername != "postgresql+psycopg"
            or url.host != host
            or (url.port, url.database) != expected
            or url.username != ("stockpilot_owner" if migration else "stockpilot_app")
            or not url.password
            or url.query
        ):
            raise ValueError
    except (ValueError, SQLAlchemyError):
        raise ValueError("Invalid local database configuration") from None
    return url


def build_engine(url: URL, *, dedicated: bool = False) -> Engine:
    options = {"connect_timeout": 5, "options": "-c lock_timeout=3000"}
    if dedicated:
        return create_engine(
            url,
            poolclass=NullPool,
            pool_pre_ping=True,
            isolation_level="READ COMMITTED",
            connect_args=options,
            hide_parameters=True,
        )
    return create_engine(
        url,
        pool_size=3,
        max_overflow=2,
        pool_timeout=3,
        pool_pre_ping=True,
        isolation_level="READ COMMITTED",
        connect_args=options,
        hide_parameters=True,
    )


@contextmanager
def transaction(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session, session.begin():
        yield session


@contextmanager
def read_transaction(engine: Engine) -> Iterator[Session]:
    """Use one read-only snapshot for related queries, including list/count."""
    with engine.connect().execution_options(
        isolation_level="REPEATABLE READ", postgresql_readonly=True
    ) as connection:
        with Session(connection) as session, session.begin():
            yield session


@contextmanager
def operation_lock(engine: Engine, key: int) -> Iterator[bool]:
    # The caller must use a dedicated NullPool engine, not the runtime pool.
    if not isinstance(engine.pool, NullPool):
        raise ValueError("Dedicated connection required")
    with engine.connect() as connection:
        acquired = bool(
            connection.execute(
                text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
            ).scalar_one()
        )
        try:
            connection.commit()
            yield acquired
        finally:
            if acquired:
                try:
                    connection.rollback()
                    released = connection.execute(
                        text("SELECT pg_advisory_unlock(:key)"), {"key": key}
                    ).scalar_one()
                    if not released:
                        raise RuntimeError("Lock release failed")
                    connection.commit()
                except BaseException:
                    connection.invalidate()
                    raise


def database_ready(engine: Engine | None) -> bool:
    if engine is None:
        return False
    try:
        with engine.connect() as connection:
            connection.execute(text("SET LOCAL statement_timeout = 3000"))
            revisions = (
                connection.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
            )
            return revisions == [EXPECTED_SCHEMA_REVISION]
    except SQLAlchemyError:
        return False
