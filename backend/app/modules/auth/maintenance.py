"""Bounded session deletion. Call from a restricted daily maintenance job."""

from datetime import datetime, timedelta

from sqlalchemy import Engine
from sqlmodel import col, select

from app.core.time import utc_now
from app.infrastructure.database import transaction
from app.modules.auth.models import AuthSession
from app.modules.auth.sessions import IDLE_AGE, _lock_accounts

# Daily runs with the one-day margin target removal within 30 days.
RETENTION = timedelta(days=29)


def _eligible(row: AuthSession, now: datetime) -> bool:
    cutoff = now - RETENTION
    return (
        row.absolute_expires_at <= cutoff
        or row.last_activity_at + IDLE_AGE <= cutoff
        or (row.revoked_at is not None and row.revoked_at <= cutoff)
    )


def cleanup_batch(engine: Engine, *, limit: int = 100) -> int:
    if not 1 <= limit <= 1000:
        raise ValueError("Invalid cleanup batch size")
    cutoff = utc_now() - RETENTION
    with transaction(engine) as session:
        candidates = session.exec(
            select(col(AuthSession.account_id), col(AuthSession.id))
            .where(
                (col(AuthSession.absolute_expires_at) <= cutoff)
                | (col(AuthSession.last_activity_at) <= cutoff - IDLE_AGE)
                | (col(AuthSession.revoked_at) <= cutoff)
            )
            .order_by(col(AuthSession.account_id), col(AuthSession.id))
            .limit(limit)
        ).all()
        accounts = _lock_accounts(session, {owner for owner, _ in candidates})
        deleted = 0
        for owner, session_id in candidates:
            if owner not in accounts or session_id is None:
                continue
            row = session.exec(
                select(AuthSession)
                .where(AuthSession.id == session_id, AuthSession.account_id == owner)
                .with_for_update()
            ).one_or_none()
            if row is not None and _eligible(row, utc_now()):
                session.delete(row)
                deleted += 1
    return deleted
