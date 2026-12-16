from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from pydantic import TypeAdapter, ValidationError

from app.api.types import (
    BIGINT_MAX,
    Amount,
    BusinessDate,
    Identifier,
    InputModel,
    Page,
    Pagination,
    Quantity,
    UtcDatetime,
)
from app.core.time import business_date, business_date_bounds


@pytest.mark.parametrize("value", [0, 1, True, "0", "01", "-1", "１", str(2**63)])
def test_identifier_rejects_invalid(value: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(Identifier).validate_python(value)


def test_identifier_boundaries() -> None:
    adapter: TypeAdapter[str] = TypeAdapter(Identifier)
    assert adapter.validate_python("1") == "1"
    assert adapter.validate_python(str(BIGINT_MAX)) == str(BIGINT_MAX)


@pytest.mark.parametrize("value", [True, "1", 1.0, -1, 1_000_000_000])
def test_quantity_rejects_invalid(value: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(Quantity).validate_python(value)


def test_amount_and_quantity() -> None:
    assert TypeAdapter(Quantity).validate_python(0) == 0
    assert TypeAdapter(Amount).validate_python(999_999_999_999_999) > 0
    with pytest.raises(ValidationError):
        TypeAdapter(Amount).validate_python(1_000_000_000_000_000)


@pytest.mark.parametrize("value", ["2026-2-01", "2026-02-29", "20260201", 1, None])
def test_date_rejects_invalid(value: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(BusinessDate).validate_python(value)


def test_dates() -> None:
    assert TypeAdapter(BusinessDate).validate_python("2024-02-29") == date(2024, 2, 29)
    instant = datetime(2026, 12, 15, 15, tzinfo=UTC)
    assert business_date(instant) == date(2026, 12, 16)
    assert business_date_bounds(date(2026, 12, 16), date(2026, 12, 16)) == (
        instant,
        instant + timedelta(days=1),
    )
    with pytest.raises(ValueError):
        business_date_bounds(date(2026, 12, 17), date(2026, 12, 16))
    with pytest.raises(ValueError):
        business_date(datetime(2026, 12, 16))
    assert (
        TypeAdapter(UtcDatetime).validate_python(
            datetime(2026, 12, 16, tzinfo=timezone(timedelta(hours=9)))
        )
        == instant
    )


def test_pagination() -> None:
    assert Pagination().offset == 0
    assert Pagination.model_validate({"page": "3", "page_size": "20"}).offset == 40
    assert Page[str](items=[], page=1, page_size=20, total=0).model_dump() == {
        "items": [],
        "page": 1,
        "page_size": 20,
        "total": 0,
    }
    for data in (
        {"page": 0},
        {"page_size": 101},
        {"page": True},
        {"page": "1.0"},
        {"page": BIGINT_MAX, "page_size": 100},
        {"unexpected": 1},
    ):
        with pytest.raises(ValidationError):
            Pagination.model_validate(data)


def test_input_model_rejects_extra() -> None:
    class Probe(InputModel):
        quantity: Quantity

    with pytest.raises(ValidationError):
        Probe.model_validate({"quantity": 1, "unexpected": 2})
