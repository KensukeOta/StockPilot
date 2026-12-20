"""Run bounded daily cleanup from an authorized scheduler (no public API)."""

from time import perf_counter
from uuid import uuid4

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.logging import configure_logging, log_security
from app.infrastructure.database import build_engine, database_ready, database_url
from app.modules.auth.maintenance import cleanup_batch

BATCH_SIZE = 100
MAX_BATCHES = 100


def run_cleanup(engine: Engine) -> int:
    total = 0
    for _ in range(MAX_BATCHES):
        count = cleanup_batch(engine, limit=BATCH_SIZE)
        total += count
        # Partial deletion can also be caused by concurrent changes.
        # Re-query until zero, with a hard bound for one invocation.
        if count == 0:
            return total
    raise RuntimeError("Cleanup batch budget exceeded")


def main() -> int:
    configure_logging()
    started = perf_counter()
    request_id = str(uuid4())
    try:
        url = database_url(Settings())
        if url is None:
            raise ValueError("Database configuration required")
        engine = build_engine(url)
        try:
            if not database_ready(engine):
                raise ValueError("Database not ready")
            count = run_cleanup(engine)
        finally:
            engine.dispose()
    except (ValueError, RuntimeError, SQLAlchemyError, OSError, KeyboardInterrupt):
        log_security(
            "session_cleanup", request_id, "error", (perf_counter() - started) * 1000
        )
        print("Session cleanup failed or incomplete; inspect and retry.")
        return 1
    log_security(
        "session_cleanup", request_id, "success", (perf_counter() - started) * 1000
    )
    print(f"Session cleanup completed: deleted={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
