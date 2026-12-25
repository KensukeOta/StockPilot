"""Shared idempotency for ordinary business mutations (not CSV failure recording)."""

import hashlib
import hmac
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, select

from app.api.errors import ApiError
from app.core.time import utc_now
from app.infrastructure.database import build_engine, read_transaction
from app.modules.auth.models import Account, AuthSession
from app.modules.auth.sessions import Identity, is_session_valid
from app.modules.operations.models import SETUP_OPERATION, Operation

UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
OPERATION_TYPES = frozenset({SETUP_OPERATION})


def parse_request_key(values: Sequence[str]) -> UUID:
    """Pass the complete header value list, never a single collapsed value."""
    if len(values) != 1 or UUID_PATTERN.fullmatch(values[0]) is None:
        raise ApiError("VALIDATION_ERROR")
    return UUID(values[0])


def _validate_json(value: object) -> None:
    if value is None or type(value) in (str, int, float, bool):
        return
    if isinstance(value, list):
        for item in value:
            _validate_json(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("JSON object keys must be strings")
            _validate_json(item)
        return
    raise ValueError("Expected normalized JSON")


def _json_bytes(value: object) -> bytes:
    _validate_json(value)
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def request_fingerprint(
    operation_type: str,
    target: dict[str, Any],
    normalized_input: dict[str, Any],
    expected_version: str | None,
) -> bytes:
    """Inputs must be validated, normalized JSON, not raw HTTP bytes or secrets."""
    if operation_type not in OPERATION_TYPES:
        raise ValueError("Unsupported operation type")
    return hashlib.sha256(
        _json_bytes(
            {
                "format": 1,
                "operation_type": operation_type,
                "target": target,
                "input": normalized_input,
                "expected_version": expected_version,
            }
        )
    ).digest()


def operation_lock_keys(account_id: int, request_key: UUID) -> tuple[int, int]:
    digest = hashlib.sha256(
        b"stockpilot:operation:v1:" + account_id.to_bytes(8, "big") + request_key.bytes
    ).digest()
    # PostgreSQL's two-int advisory namespace is distinct from the existing
    # single-bigint auth, migration and store locks.
    return (
        int.from_bytes(digest[:4], "big", signed=True),
        int.from_bytes(digest[4:8], "big", signed=True),
    )


@dataclass(frozen=True)
class OperationResult:
    http_status: int
    body: dict[str, Any] = field(repr=False)


@dataclass(frozen=True)
class OperationOutcome:
    result: OperationResult
    replayed: bool


@dataclass(frozen=True)
class OperationStatus:
    request_key: UUID
    status: Literal["pending", "success", "failed"]
    result: OperationResult | None


def _validate_result(result: OperationResult, *, success: bool) -> OperationResult:
    status = result.http_status
    valid = (
        type(status) is int
        and (200 <= status <= 299 if success else 400 <= status <= 599)
        and isinstance(result.body, dict)
        and "request_id" not in result.body
    )
    if not valid:
        raise ValueError("Invalid operation result")
    # Validate JSON compatibility and detach the stored result from caller state.
    body = json.loads(_json_bytes(result.body))
    return OperationResult(status, body)


def _saved_status(row: Operation) -> OperationStatus:
    if row.status == "pending":
        if row.result_data is not None or row.finished_at is not None:
            raise ApiError("INTERNAL_ERROR")
        return OperationStatus(row.request_key, "pending", None)
    if row.status not in ("success", "failed"):
        raise ApiError("INTERNAL_ERROR")
    data = row.result_data
    if data is None or row.finished_at is None or set(data) != {"http_status", "body"}:
        raise ApiError("INTERNAL_ERROR")
    try:
        result = _validate_result(
            OperationResult(data["http_status"], data["body"]),
            success=row.status == "success",
        )
    except (TypeError, ValueError, RecursionError):
        raise ApiError("INTERNAL_ERROR") from None
    status: Literal["success", "failed"] = (
        "success" if row.status == "success" else "failed"
    )
    return OperationStatus(row.request_key, status, result)


def _require_identity(session: Session, identity: Identity, *, lock: bool) -> None:
    # Same account -> session order as auth. The caller has already authenticated
    # the token; this is a second check against revocation and expiry, not auth.
    account_query = select(Account).where(col(Account.id) == identity.account_id)
    session_query = select(AuthSession).where(
        col(AuthSession.id) == identity.session_id,
        AuthSession.account_id == identity.account_id,
    )
    if lock:
        account_query = account_query.with_for_update(read=True)
        session_query = session_query.with_for_update(read=True)
    account = session.exec(account_query).one_or_none()
    row = session.exec(session_query).one_or_none()
    if account is None or row is None or not is_session_valid(account, row, utc_now()):
        raise ApiError("UNAUTHENTICATED")


def _find(
    session: Session, identity: Identity, request_key: UUID, *, lock: bool
) -> Operation | None:
    query = select(Operation).where(
        Operation.account_id == identity.account_id,
        Operation.request_key == request_key,
    )
    if lock:
        query = query.with_for_update()
    row = session.exec(query).one_or_none()
    if row is not None and row.owner_session_id != identity.session_id:
        raise ApiError("NOT_FOUND")
    return row


def lookup_operation(
    engine: Engine, identity: Identity, request_key: UUID
) -> OperationStatus:
    """A read-only snapshot. Polling must not extend session idle lifetime."""
    try:
        with read_transaction(engine) as session:
            _require_identity(session, identity, lock=False)
            row = _find(session, identity, request_key, lock=False)
            if row is None:
                raise ApiError("NOT_FOUND")
            return _saved_status(row)
    except SQLAlchemyError:
        raise ApiError("SERVICE_UNAVAILABLE") from None


def _unlock(connection: Connection, keys: dict[str, int]) -> None:
    # NullPool closes the physical connection even if explicit unlock fails.
    # Never issue SQL on a replacement connection after invalidation.
    try:
        connection.rollback()
        if not connection.invalidated:
            released = connection.execute(
                text("SELECT pg_advisory_unlock(:a, :b)"), keys
            ).scalar_one()
            if not released:
                connection.invalidate()
            else:
                connection.commit()
    except SQLAlchemyError:
        connection.invalidate()


def execute_operation(
    engine: Engine,
    identity: Identity,
    request_key: UUID,
    *,
    operation_type: str,
    target: dict[str, Any],
    normalized_input: dict[str, Any],
    expected_version: str | None,
    work: Callable[[Session, int], OperationResult],
) -> OperationOutcome:
    """Run trusted business code once, committing it with its successful result.

    work uses only the supplied session; it must not commit, roll back, call
    external services or return anything other than a safe public response DTO.
    CSV's separate failed-result transaction is deliberately not implemented here.
    """
    digest = request_fingerprint(
        operation_type, target, normalized_input, expected_version
    )
    a, b = operation_lock_keys(identity.account_id, request_key)
    keys = {"a": a, "b": b}
    dedicated = build_engine(engine.url, dedicated=True)
    commit_started = False
    try:
        with dedicated.connect() as connection:
            acquired = bool(
                connection.execute(
                    text("SELECT pg_try_advisory_lock(:a, :b)"), keys
                ).scalar_one()
            )
            if not acquired:
                raise ApiError("RESULT_UNKNOWN")
            try:
                # Keep the transaction started by pg_try_advisory_lock open.
                # Session.commit only flushes into this external transaction;
                # the physical commit below is the only success boundary.
                outer = connection.get_transaction()
                with (
                    Session(
                        connection, join_transaction_mode="rollback_only"
                    ) as session,
                    session.begin(),
                ):
                    _require_identity(session, identity, lock=True)
                    row = _find(session, identity, request_key, lock=True)
                    if row is not None:
                        if (
                            row.operation_type != operation_type
                            or not hmac.compare_digest(row.request_digest, digest)
                        ):
                            raise ApiError("IDEMPOTENCY_MISMATCH")
                        saved = _saved_status(row)
                        if saved.result is None:
                            raise ApiError("RESULT_UNKNOWN")
                        outcome = OperationOutcome(saved.result, replayed=True)
                    else:
                        row = Operation(
                            account_id=identity.account_id,
                            request_key=request_key,
                            operation_type=operation_type,
                            request_digest=digest,
                            created_at=utc_now(),
                            owner_session_id=identity.session_id,
                        )
                        session.add(row)
                        session.flush()
                        if row.id is None:
                            raise RuntimeError("Operation reservation failed")
                        result = _validate_result(work(session, row.id), success=True)
                        if (
                            not session.in_transaction()
                            or connection.get_transaction() is not outer
                            or connection.invalidated
                            or row.status != "pending"
                        ):
                            raise RuntimeError("Invalid operation transaction")
                        row.status = "success"
                        row.finished_at = max(utc_now(), row.created_at)
                        row.result_data = {
                            "http_status": result.http_status,
                            "body": result.body,
                        }
                        session.flush()
                        outcome = OperationOutcome(result, replayed=False)
                commit_started = not outcome.replayed
                connection.commit()
                return outcome
            finally:
                _unlock(connection, keys)
    except SQLAlchemyError:
        raise ApiError(
            "RESULT_UNKNOWN" if commit_started else "SERVICE_UNAVAILABLE"
        ) from None
    finally:
        dedicated.dispose()
