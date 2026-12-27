from sqlalchemy import text

from alembic import context
from app.core.config import Settings
from app.infrastructure.database import build_engine, database_url
from app.infrastructure.models import metadata
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.operations import models as operation_models  # noqa: F401
from app.modules.setup import models as setup_models  # noqa: F401

url = database_url(Settings(), migration=True)
if url is None:
    raise RuntimeError("Migration database URL required")
if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported in this foundation")
engine = build_engine(url, dedicated=True)
try:
    with engine.connect() as connection:
        connection.execute(text("SELECT pg_advisory_lock(731003001)"))
        connection.commit()
        try:
            context.configure(connection=connection, target_metadata=metadata)
            with context.begin_transaction():
                context.run_migrations()
            with connection.begin():
                if (
                    connection.execute(
                        text("SELECT to_regclass('public.alembic_version')")
                    ).scalar_one()
                    is not None
                ):
                    connection.execute(
                        text(
                            "REVOKE INSERT, UPDATE, DELETE "
                            "ON alembic_version FROM stockpilot_app"
                        )
                    )
        finally:
            connection.rollback()
            connection.execute(text("SELECT pg_advisory_unlock(731003001)"))
            connection.commit()
finally:
    engine.dispose()
