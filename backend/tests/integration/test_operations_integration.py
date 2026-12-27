import os
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import OperationalError
from sqlmodel import Session

from app.api.errors import ApiError
from app.core.config import Settings
from app.core.time import utc_now
from app.infrastructure.database import build_engine, database_url, transaction
from app.modules.auth.models import Account, AuthSession
from app.modules.auth.sessions import ABSOLUTE_AGE, Identity
from app.modules.operations.models import SETUP_OPERATION, Operation
from app.modules.operations.service import (
    OperationOutcome,
    OperationResult,
    execute_operation,
    lookup_operation,
    request_fingerprint,
)


@pytest.fixture
def db() -> Iterator[Engine]:
    if os.getenv("STOCKPILOT_DB_TEST") != "1":
        pytest.skip("Explicit database test opt-in required")
    url = database_url(Settings(_env_file=None, app_env="test"))
    assert url is not None
    engine = build_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


def _add_session(session: Session, account_id: int, email: str) -> Identity:
    now = utc_now()
    row = AuthSession(
        account_id=account_id,
        token_digest=uuid4().bytes + uuid4().bytes,
        created_at=now,
        last_activity_at=now,
        absolute_expires_at=now + ABSOLUTE_AGE,
    )
    session.add(row)
    session.flush()
    assert row.id is not None
    return Identity(account_id, row.id, email)


@pytest.fixture
def identities(db: Engine) -> Iterator[tuple[Identity, Identity, Identity]]:
    ids: list[int] = []
    with transaction(db) as session:
        email = f"operation-probe-{uuid4().hex}@example.invalid"
        first = Account(email=email, password_hash="synthetic-placeholder")
        other = Account(
            email=f"operation-probe-{uuid4().hex}@example.invalid",
            password_hash="synthetic-placeholder",
        )
        session.add(first)
        session.add(other)
        session.flush()
        assert first.id is not None
        assert other.id is not None
        ids.extend([first.id, other.id])
        a = _add_session(session, first.id, first.email)
        b = _add_session(session, first.id, first.email)
        c = _add_session(session, other.id, other.email)
    try:
        yield a, b, c
    finally:
        # App cannot delete accounts/operations. Keep synthetic operation history
        # attached to disabled accounts; remove their test sessions only.
        with transaction(db) as session:
            for account_id in ids:
                session.execute(
                    text("UPDATE accounts SET is_active = false WHERE id = :id"),
                    {"id": account_id},
                )
                session.execute(
                    text("DELETE FROM sessions WHERE account_id = :id"),
                    {"id": account_id},
                )


def _run(
    db: Engine,
    identity: Identity,
    key: UUID,
    work: Callable[[Session, int], OperationResult],
    *,
    version: str | None = None,
) -> OperationOutcome:
    return execute_operation(
        db,
        identity,
        key,
        operation_type=SETUP_OPERATION,
        target={"id": "1"},
        normalized_input={"start_date": "2026-01-01"},
        expected_version=version,
        work=work,
    )


def _work(session: Session, operation_id: int) -> OperationResult:
    # A database read verifies the supplied session; no real store mutation.
    assert session.execute(text("SELECT 1")).scalar_one() == 1
    return OperationResult(200, {"operation_id": str(operation_id)})


def _never(session: Session, operation_id: int) -> OperationResult:
    pytest.fail("Business callback must not run on replay or rejection")


def test_replay_and_ownership(
    db: Engine, identities: tuple[Identity, Identity, Identity]
) -> None:
    a, b, c = identities
    key = uuid4()
    first = _run(db, a, key, _work)
    assert not first.replayed
    replay = _run(db, a, key, _never)
    assert replay.replayed
    assert replay.result == first.result
    assert lookup_operation(db, a, key).result == first.result
    for owner, version, expected in (
        (a, "1", "IDEMPOTENCY_MISMATCH"),
        (b, None, "NOT_FOUND"),
        (b, "1", "NOT_FOUND"),
    ):
        with pytest.raises(ApiError) as error:
            _run(db, owner, key, _never, version=version)
        assert error.value.code == expected
    for owner in (b, c):
        with pytest.raises(ApiError) as error:
            lookup_operation(db, owner, key)
        assert error.value.code == "NOT_FOUND"
    assert not _run(db, c, key, _work).replayed
    assert lookup_operation(db, c, key).result != first.result

    with transaction(db) as session:
        session.execute(
            text("UPDATE sessions SET revoked_at = :now WHERE id = :id"),
            {"now": utc_now(), "id": a.session_id},
        )
    with pytest.raises(ApiError) as error:
        _run(db, a, key, _never)
    assert error.value.code == "UNAUTHENTICATED"
    with pytest.raises(ApiError) as error:
        lookup_operation(db, a, key)
    assert error.value.code == "UNAUTHENTICATED"


def _version(db: Engine, account_id: int) -> int:
    with db.connect() as conn:
        return int(
            conn.execute(
                text("SELECT version FROM accounts WHERE id = :id"), {"id": account_id}
            ).scalar_one()
        )


def test_rollback_and_retry(
    db: Engine, identities: tuple[Identity, Identity, Identity]
) -> None:
    a = identities[0]
    key = uuid4()
    before = _version(db, a.account_id)

    def rejected(session: Session, operation_id: int) -> OperationResult:
        assert operation_id > 0
        session.execute(
            text("UPDATE accounts SET version = version + 1 WHERE id = :id"),
            {"id": a.account_id},
        )
        raise ApiError("INVALID_STATE")

    with pytest.raises(ApiError) as error:
        _run(db, a, key, rejected)
    assert error.value.code == "INVALID_STATE"
    assert _version(db, a.account_id) == before
    with pytest.raises(ApiError) as error:
        lookup_operation(db, a, key)
    assert error.value.code == "NOT_FOUND"

    def accepted(session: Session, operation_id: int) -> OperationResult:
        session.execute(
            text("UPDATE accounts SET version = version + 1 WHERE id = :id"),
            {"id": a.account_id},
        )
        return _work(session, operation_id)

    first = _run(db, a, key, accepted)
    assert _version(db, a.account_id) == before + 1
    assert _run(db, a, key, _never).result == first.result
    assert _version(db, a.account_id) == before + 1


def test_parallel_same_key(
    db: Engine, identities: tuple[Identity, Identity, Identity]
) -> None:
    a = identities[0]
    key = uuid4()
    entered, release = Event(), Event()

    def blocked(session: Session, operation_id: int) -> OperationResult:
        entered.set()
        if not release.wait(10):
            raise RuntimeError("Test release timed out")
        return _work(session, operation_id)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_run, db, a, key, blocked)
        try:
            assert entered.wait(5)
            with pytest.raises(ApiError) as error:
                _run(db, a, key, _never)
            assert error.value.code == "RESULT_UNKNOWN"
            with pytest.raises(ApiError) as error:
                lookup_operation(db, a, key)
            assert error.value.code == "NOT_FOUND"
        finally:
            release.set()
        first = future.result(timeout=10)
    assert _run(db, a, key, _never).result == first.result


@pytest.mark.parametrize("committed", [False, True])
def test_commit_ack_failure(
    db: Engine,
    identities: tuple[Identity, Identity, Identity],
    monkeypatch: pytest.MonkeyPatch,
    committed: bool,
) -> None:
    a = identities[0]
    key = uuid4()
    original = Connection.commit
    injected = False

    def fail_once(connection: Connection) -> None:
        nonlocal injected
        if injected:
            original(connection)
            return
        injected = True
        if committed:
            original(connection)
        raise OperationalError("simulated commit failure", None, RuntimeError("probe"))

    with monkeypatch.context() as patch:
        patch.setattr(Connection, "commit", fail_once)
        with pytest.raises(ApiError) as error:
            _run(db, a, key, _work)
        assert error.value.code == "RESULT_UNKNOWN"
    assert injected
    if committed:
        saved = lookup_operation(db, a, key)
        replay = _run(db, a, key, _never)
        assert replay.replayed and replay.result == saved.result
    else:
        with pytest.raises(ApiError) as error:
            lookup_operation(db, a, key)
        assert error.value.code == "NOT_FOUND"
        assert not _run(db, a, key, _work).replayed


def test_pending_and_failed_result(
    db: Engine, identities: tuple[Identity, Identity, Identity]
) -> None:
    a = identities[0]
    key = uuid4()
    with transaction(db) as session:
        row = Operation(
            account_id=a.account_id,
            request_key=key,
            operation_type=SETUP_OPERATION,
            request_digest=request_fingerprint(
                SETUP_OPERATION,
                {"id": "1"},
                {"start_date": "2026-01-01"},
                None,
            ),
            created_at=utc_now(),
            owner_session_id=a.session_id,
        )
        session.add(row)
        session.flush()
        assert row.id is not None
        operation_id = row.id

    assert lookup_operation(db, a, key).status == "pending"
    with pytest.raises(ApiError) as error:
        _run(db, a, key, _never)
    assert error.value.code == "RESULT_UNKNOWN"

    # Simulate a future failure-recording workflow; ordinary _run never saves
    # failed results. Confirm replay and lookup do not execute business code.
    with transaction(db) as session:
        saved_row = session.get(Operation, operation_id)
        assert saved_row is not None
        saved_row.status = "failed"
        saved_row.finished_at = utc_now()
        saved_row.result_data = {"http_status": 409, "body": {"code": "INVALID_STATE"}}

    saved = lookup_operation(db, a, key)
    assert saved.status == "failed"
    assert saved.result == OperationResult(409, {"code": "INVALID_STATE"})
    replay = _run(db, a, key, _never)
    assert replay.replayed and replay.result == saved.result
