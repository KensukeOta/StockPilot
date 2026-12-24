from unittest.mock import MagicMock

import pytest
from sqlalchemy import Engine

from app.infrastructure.database import EXPECTED_SCHEMA_REVISION, database_ready
from app.infrastructure.models import metadata
from app.modules.auth.models import Account, AuthSession


def test_auth_metadata() -> None:
    assert Account.metadata is metadata
    assert AuthSession.metadata is metadata
    accounts = metadata.tables["accounts"]
    sessions = metadata.tables["sessions"]
    assert {constraint.name for constraint in accounts.constraints} == {
        "pk_accounts",
        "uq_accounts_email",
        "ck_accounts_email_nonempty",
        "ck_accounts_password_hash_nonempty",
        "ck_accounts_version",
    }
    assert {constraint.name for constraint in sessions.constraints} == {
        "pk_sessions",
        "fk_sessions_account_id",
        "uq_sessions_token_digest",
        "ck_sessions_digest_length",
        "ck_sessions_absolute_expiry",
        "ck_sessions_activity",
        "ck_sessions_revoked_at",
    }
    assert {index.name for index in sessions.indexes} == {
        "ix_sessions_account_id",
        "ix_sessions_absolute_expires_at",
    }
    for table in (accounts, sessions):
        identity = table.c.id.identity
        assert identity is not None
        assert identity.always
    foreign_key = next(iter(sessions.c.account_id.foreign_keys))
    assert foreign_key.target_fullname == "accounts.id"
    assert foreign_key.ondelete == foreign_key.onupdate == "RESTRICT"


@pytest.mark.parametrize(
    ("revisions", "expected"),
    [
        ([EXPECTED_SCHEMA_REVISION], True),
        (["0001_foundation"], False),
        (["0002_auth"], False),
        (["future_revision"], False),
        ([], False),
        ([EXPECTED_SCHEMA_REVISION, "other_head"], False),
    ],
)
def test_schema_revision_must_match_exactly(
    revisions: list[str], expected: bool
) -> None:
    engine = MagicMock(spec=Engine)
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalars.return_value.all.return_value = revisions
    assert database_ready(engine) is expected
