import re
from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.time import as_utc

BIGINT_MAX = 2**63 - 1
QUANTITY_MAX = 999_999_999
UNIT_PRICE_MAX = 999_999
AMOUNT_MAX = 999_999_999_999_999


def _positive_bigint(value: object) -> str:
    if (
        not isinstance(value, str)
        or re.fullmatch(r"[1-9][0-9]{0,18}", value) is None
        or int(value) > BIGINT_MAX
    ):
        raise ValueError("Positive BIGINT decimal string required")
    return value


def _business_date(value: object) -> date:
    if (
        not isinstance(value, str)
        or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None
    ):
        raise ValueError("YYYY-MM-DD required")
    return date.fromisoformat(value)


def _query_integer(value: object) -> object:
    if isinstance(value, str):
        if re.fullmatch(r"[1-9][0-9]{0,18}", value) is None:
            raise ValueError("Positive decimal integer required")
        return int(value)
    return value


Identifier = Annotated[str, BeforeValidator(_positive_bigint)]
Version = Identifier
Quantity = Annotated[int, Field(strict=True, ge=0, le=QUANTITY_MAX)]
PositiveQuantity = Annotated[int, Field(strict=True, ge=1, le=QUANTITY_MAX)]
UnitPrice = Annotated[int, Field(strict=True, ge=0, le=UNIT_PRICE_MAX)]
Amount = Annotated[int, Field(strict=True, ge=0, le=AMOUNT_MAX)]
AggregateInteger = Annotated[
    str, StringConstraints(strict=True, pattern=r"^(0|-?[1-9][0-9]*)$")
]
BusinessDate = Annotated[date, BeforeValidator(_business_date)]
UtcDatetime = Annotated[datetime, Field(strict=True), AfterValidator(as_utc)]
PageNumber = Annotated[int, Field(strict=True, ge=1, le=BIGINT_MAX)]
PageSize = Annotated[int, Field(strict=True, ge=1, le=100)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Pagination(InputModel):
    page: Annotated[PageNumber, BeforeValidator(_query_integer)] = 1
    page_size: Annotated[PageSize, BeforeValidator(_query_integer)] = 20

    @model_validator(mode="after")
    def validate_offset(self) -> Self:
        if self.offset > BIGINT_MAX:
            raise ValueError("Pagination offset exceeds BIGINT range")
        return self

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page[T](BaseModel):
    items: list[T]
    page: PageNumber
    page_size: PageSize
    total: Annotated[int, Field(strict=True, ge=0)]


class VersionRef(BaseModel):
    id: Identifier
    version: Version
