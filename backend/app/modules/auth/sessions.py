"""Authentication transactions. Never return ORM rows or log credential values."""

import base64
import hashlib
import re
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from argon2.exceptions import HashingError
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session, col, select

from app.api.errors import ApiError
from app.core.time import utc_now
from app.infrastructure.database import (
    build_engine,
    operation_lock,
    read_transaction,
    transaction,
)
from app.modules.auth.models import Account, AuthSession
from app.modules.auth.passwords import (
    DUMMY_HASH,
    HASHER,
    hash_password,
    verify_password,
)

ABSOLUTE_AGE = timedelta(hours=12)
IDLE_AGE = timedelta(minutes=30)
# Reserved separately from migrations and business operation locks.
HASH_SLOTS = (731003101, 731003102)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


@dataclass(frozen=True)
class Identity:
    account_id: int
    session_id: int
    email: str = field(repr=False)


@dataclass(frozen=True)
class LoginResult:
    identity: Identity
    token: str = field(repr=False)
    expires_at: datetime


@dataclass(frozen=True)
class CredentialSnapshot:
    account_id: int
    version: int
    credentials_changed_at: datetime | None
    password_hash: str = field(repr=False)
    active: bool


def token_digest(token: str | None) -> bytes | None:
    if token is None or TOKEN_PATTERN.fullmatch(token) is None:
        return None
    decoded = base64.urlsafe_b64decode(token + "=")
    if (
        len(decoded) != 32
        or base64.urlsafe_b64encode(decoded).decode().rstrip("=") != token
    ):
        return None
    return hashlib.sha256(token.encode("ascii")).digest()


def is_session_valid(account: Account, row: AuthSession, now: datetime) -> bool:
    return (
        account.is_active
        and row.revoked_at is None
        and now < row.absolute_expires_at
        and now < row.last_activity_at + IDLE_AGE
    )


@contextmanager
def hash_slot(engine: Engine) -> Iterator[None]:
    """Bound simultaneous login hash work across processes sharing this DB."""
    dedicated = build_engine(engine.url, dedicated=True)
    try:
        for key in HASH_SLOTS:
            with operation_lock(dedicated, key) as acquired:
                if acquired:
                    yield
                    return
        raise ApiError("RATE_LIMITED", retry_after=1)
    finally:
        dedicated.dispose()


@contextmanager
def database_errors() -> Iterator[None]:
    try:
        yield
    except SQLAlchemyError:
        raise ApiError("SERVICE_UNAVAILABLE") from None


def _snapshot(engine: Engine, email: str) -> CredentialSnapshot | None:
    with read_transaction(engine) as session:
        account = session.exec(
            select(Account).where(Account.email == email)
        ).one_or_none()
        if account is None or account.id is None:
            return None
        return CredentialSnapshot(
            account.id,
            account.version,
            account.credentials_changed_at,
            account.password_hash,
            account.is_active,
        )


def _lock_accounts(session: Session, ids: set[int]) -> dict[int, Account]:
    rows = session.exec(
        select(Account)
        .where(col(Account.id).in_(sorted(ids)))
        .order_by(col(Account.id))
        .with_for_update()
    ).all()
    return {row.id: row for row in rows if row.id is not None}


def _owner(session: Session, digest: bytes | None) -> int | None:
    if digest is None:
        return None
    return session.exec(
        select(AuthSession.account_id).where(AuthSession.token_digest == digest)
    ).one_or_none()


def _locked_session(session: Session, digest: bytes, owner: int) -> AuthSession | None:
    return session.exec(
        select(AuthSession)
        .where(AuthSession.token_digest == digest, AuthSession.account_id == owner)
        .with_for_update()
    ).one_or_none()


def _revoke(row: AuthSession, now: datetime) -> None:
    if row.revoked_at is None:
        row.revoked_at = max(now, row.created_at)


def _insert_session(
    session: Session,
    account_id: int,
    now: datetime,
) -> tuple[AuthSession, str]:
    for _ in range(3):
        token = secrets.token_urlsafe(32)
        digest = token_digest(token)
        assert digest is not None
        try:
            with session.begin_nested():
                row = AuthSession(
                    account_id=account_id,
                    token_digest=digest,
                    created_at=now,
                    last_activity_at=now,
                    absolute_expires_at=now + ABSOLUTE_AGE,
                )
                session.add(row)
                session.flush()
            return row, token
        except IntegrityError as exc:
            constraint = getattr(
                getattr(exc.orig, "diag", None), "constraint_name", None
            )
            if constraint != "uq_sessions_token_digest":
                raise
    raise ApiError("SERVICE_UNAVAILABLE")


def login(
    engine: Engine, email: str, password: str, old_digest: bytes | None
) -> LoginResult:
    """Inputs must be normalized and validated before entering this function."""
    with database_errors():
        snapshot = _snapshot(engine, email)
        encoded = snapshot.password_hash if snapshot and snapshot.active else DUMMY_HASH
        try:
            with hash_slot(engine):
                valid = verify_password(encoded, password)
                if not valid or snapshot is None or not snapshot.active:
                    raise ApiError("UNAUTHENTICATED")
                replacement = (
                    hash_password(password)
                    if HASHER.check_needs_rehash(encoded)
                    else None
                )
        except (HashingError, ValueError, RuntimeError):
            # Do not expose hashing failures or a lost advisory lock to clients.
            raise ApiError("SERVICE_UNAVAILABLE") from None

        with transaction(engine) as session:
            old_owner = _owner(session, old_digest)
            ids = {snapshot.account_id}
            if old_owner is not None:
                ids.add(old_owner)
            accounts = _lock_accounts(session, ids)
            account = accounts.get(snapshot.account_id)
            if (
                account is None
                or not account.is_active
                or account.version != snapshot.version
                or account.credentials_changed_at != snapshot.credentials_changed_at
                or account.password_hash != snapshot.password_hash
            ):
                raise ApiError("UNAUTHENTICATED")
            old_row = None
            if (
                old_digest is not None
                and old_owner is not None
                and old_owner in accounts
            ):
                old_row = _locked_session(session, old_digest, old_owner)
            now = utc_now()
            if old_row is not None:
                _revoke(old_row, now)
            if replacement is not None:
                # A parameter-only rehash is not a credential change.
                account.password_hash = replacement
                account.updated_at = now
            row, token = _insert_session(session, snapshot.account_id, now)
            assert row.id is not None
            result = LoginResult(
                Identity(snapshot.account_id, row.id, account.email),
                token,
                row.absolute_expires_at,
            )
        return result


def authenticate(
    engine: Engine,
    digest: bytes | None,
    *,
    extend_idle: bool = False,
) -> Identity:
    if digest is None:
        raise ApiError("UNAUTHENTICATED")
    with database_errors(), transaction(engine) as session:
        owner = _owner(session, digest)
        if owner is None:
            raise ApiError("UNAUTHENTICATED")
        account = _lock_accounts(session, {owner}).get(owner)
        row = _locked_session(session, digest, owner)
        now = utc_now()
        if (
            account is None
            or row is None
            or row.id is None
            or not is_session_valid(account, row, now)
        ):
            raise ApiError("UNAUTHENTICATED")
        if extend_idle:
            row.last_activity_at = max(now, row.last_activity_at)
        identity = Identity(owner, row.id, account.email)
    return identity


def logout(engine: Engine, digest: bytes | None) -> None:
    with database_errors(), transaction(engine) as session:
        # Even absent/invalid tokens must not hide a database outage.
        session.execute(text("SELECT 1 FROM sessions LIMIT 0"))
        owner = _owner(session, digest)
        if owner is None or digest is None:
            return
        accounts = _lock_accounts(session, {owner})
        if owner in accounts:
            row = _locked_session(session, digest, owner)
            if row is not None:
                _revoke(row, utc_now())
