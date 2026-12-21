import json
import logging
from datetime import UTC, datetime

LOGGER = logging.getLogger("stockpilot.request")


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    LOGGER.handlers[:] = [handler]
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False


def log_request(request_id: str, status: int, duration_ms: float) -> None:
    LOGGER.info(
        json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "event": "http_request",
                "request_id": request_id,
                "status": status,
                "result": "success" if status < 400 else "error",
                "duration_ms": round(duration_ms, 3),
            }
        )
    )


def log_security(
    event: str,
    request_id: str,
    result: str,
    duration_ms: float,
    *,
    status: int | None = None,
    account_id: int | None = None,
) -> None:
    # Callers pass fixed event names and internal identifiers only.
    LOGGER.info(
        json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "event": event,
                "request_id": request_id,
                "result": result,
                "status": status,
                "duration_ms": round(duration_ms, 3),
                "account_id": account_id,
            }
        )
    )
