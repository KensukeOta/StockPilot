from datetime import date
from unittest.mock import Mock

import pytest

from app.api.errors import ApiError
from app.api.types import BIGINT_MAX
from app.modules.setup.models import StoreSettings
from app.modules.setup.schemas import SetupInput
from app.modules.setup.service import (
    BusinessFacts,
    business_facts,
    setup_response,
    validate_change,
)

TODAY = date(2026, 1, 2)
EMPTY = BusinessFacts(0, 0, False, False)


@pytest.mark.parametrize(
    ("start", "facts", "status", "changeable"),
    [
        (None, EMPTY, "unset", True),
        (TODAY, EMPTY, "in_progress", True),
        (TODAY, BusinessFacts(2, 0, False, False), "in_progress", True),
        (TODAY, BusinessFacts(2, 1, True, False), "in_progress", False),
        (TODAY, BusinessFacts(2, 2, True, False), "completed", False),
        (TODAY, BusinessFacts(0, 0, True, True), "in_progress", False),
        (TODAY, BusinessFacts(1, 0, False, True), "in_progress", False),
    ],
)
def test_status(
    start: date | None, facts: BusinessFacts, status: str, changeable: bool
) -> None:
    dto = setup_response(StoreSettings(start_date=start), facts)
    assert dto.status == status
    assert dto.can_change_start_date is changeable
    assert dto.version == (None if start is None else "1")
    assert dto.active_count == facts.active_count
    assert dto.initialized_count == facts.initialized_count
    assert dto.uninitialized_count == facts.active_count - facts.initialized_count


@pytest.mark.parametrize(
    ("start", "version", "expected", "day", "facts", "code"),
    [
        (None, 1, "1", "2026-01-02", EMPTY, "VERSION_CONFLICT"),
        (TODAY, 2, None, "2026-01-02", EMPTY, "VERSION_CONFLICT"),
        (TODAY, 2, "1", "2026-01-02", EMPTY, "VERSION_CONFLICT"),
        (None, 1, None, "2026-01-03", EMPTY, "VALIDATION_ERROR"),
        (
            TODAY,
            2,
            "2",
            "2026-01-01",
            BusinessFacts(0, 0, True, False),
            "INVALID_STATE",
        ),
        (
            TODAY,
            2,
            "2",
            "2026-01-01",
            BusinessFacts(0, 0, False, True),
            "INVALID_STATE",
        ),
        (
            TODAY,
            BIGINT_MAX,
            str(BIGINT_MAX),
            "2026-01-02",
            EMPTY,
            "SERVICE_UNAVAILABLE",
        ),
    ],
)
def test_change_rejected(
    start: date | None,
    version: int,
    expected: str | None,
    day: str,
    facts: BusinessFacts,
    code: str,
) -> None:
    body = SetupInput.model_validate({"start_date": day, "expected_version": expected})
    with pytest.raises(ApiError, match=code):
        validate_change(
            StoreSettings(start_date=start, version=version), facts, body, TODAY
        )


def test_change_allowed() -> None:
    body = SetupInput.model_validate(
        {"start_date": "2026-01-02", "expected_version": None}
    )
    validate_change(StoreSettings(), EMPTY, body, TODAY)


@pytest.mark.parametrize(
    ("revision", "absent"),
    [(["0004_future"], True), ([], True), (["0003_setup_operations"], False)],
)
def test_schema_guard(revision: list[str], absent: bool) -> None:
    session = Mock()
    session.execute.return_value.scalars.return_value.all.return_value = revision
    session.execute.return_value.scalar_one.return_value = absent
    with pytest.raises(ApiError, match="SERVICE_UNAVAILABLE"):
        business_facts(session)


def test_invalid_counts() -> None:
    with pytest.raises(ApiError, match="SERVICE_UNAVAILABLE"):
        setup_response(StoreSettings(), BusinessFacts(0, 1, False, False))
