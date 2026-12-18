"""Operator account changes; account lock precedes session updates."""

from collections.abc import Collection
from typing import Literal

from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app.core.time import utc_now
from app.infrastructure.database import transaction
from app.modules.auth.models import Account
from app.modules.auth.passwords import (
    hash_password,
    normalize_email,
    validate_new_password,
)


def create_account(
    engine: Engine, email: str, password: str, weak: Collection[str]
) -> int:
    email = normalize_email(email)
    validate_new_password(password, email, weak)
    encoded = hash_password(password)
    try:
        with transaction(engine) as session:
            account = Account(email=email, password_hash=encoded)
            session.add(account)
            session.flush()
            assert account.id is not None
            account_id = account.id
    except IntegrityError:
        raise ValueError("Account could not be created") from None
    return account_id


def change_account(
    engine: Engine,
    email: str,
    action: Literal["password", "disable", "enable"],
    *,
    password: str | None = None,
    weak: Collection[str] = (),
) -> int:
    email = normalize_email(email)
    encoded = None
    if action == "password":
        if password is None:
            raise ValueError("Password required")
        validate_new_password(password, email, weak)
        encoded = hash_password(password)
    elif action not in {"disable", "enable"}:
        raise ValueError("Invalid account action")
    with transaction(engine) as session:
        account = session.exec(
            select(Account).where(Account.email == email).with_for_update()
        ).one_or_none()
        if account is None or account.id is None:
            raise ValueError("Account not found")
        account_id = account.id
        now = utc_now()
        if encoded is not None:
            account.password_hash = encoded
        else:
            account.is_active = action == "enable"
        account.updated_at = now
        account.credentials_changed_at = now
        account.version += 1
        session.execute(
            text(
                "UPDATE sessions SET revoked_at = GREATEST(:now, created_at) "
                "WHERE account_id = :id AND revoked_at IS NULL"
            ),
            {"now": now, "id": account_id},
        )
    return account_id
