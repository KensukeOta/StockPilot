import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.auth.models import Account, AuthSession
from app.modules.auth.sessions import (
    ABSOLUTE_AGE,
    IDLE_AGE,
    is_session_valid,
    token_digest,
)


def test_token_digest() -> None:
    raw = secrets.token_bytes(32)
    canonical = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    assert len(canonical) == 43
    assert token_digest(canonical) == hashlib.sha256(canonical.encode()).digest()
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    # Last base64 sextet has two padding bits, which must be zero.
    noncanonical = canonical[:-1] + alphabet[alphabet.index(canonical[-1]) + 1]
    for token in (None, "", canonical + "=", noncanonical, "x" * 42, "あ" * 43):
        assert token_digest(token) is None


@pytest.mark.parametrize(
    ("age", "activity", "revoked", "active", "expected"),
    [
        (timedelta(minutes=29), timedelta(0), False, True, True),
        (IDLE_AGE, timedelta(0), False, True, False),
        (ABSOLUTE_AGE, timedelta(hours=11, minutes=59), False, True, False),
        (timedelta(0), timedelta(0), True, True, False),
        (timedelta(0), timedelta(0), False, False, False),
    ],
)
def test_session_validity(
    age: timedelta,
    activity: timedelta,
    revoked: bool,
    active: bool,
    expected: bool,
) -> None:
    start = datetime(2026, 12, 1, tzinfo=UTC)
    account = Account(
        email="probe@example.invalid", password_hash="fixture", is_active=active
    )
    row = AuthSession(
        account_id=1,
        token_digest=b"a" * 32,
        created_at=start,
        last_activity_at=start + activity,
        absolute_expires_at=start + ABSOLUTE_AGE,
        revoked_at=start if revoked else None,
    )
    assert is_session_valid(account, row, start + age) is expected
