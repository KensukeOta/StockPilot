from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.api.types import BusinessDate, InputModel, Version


class SetupInput(InputModel):
    start_date: BusinessDate
    expected_version: Version | None


class SetupResponse(BaseModel):
    start_date: date | None
    version: Version | None
    status: Literal["unset", "in_progress", "completed"]
    active_count: int
    initialized_count: int
    uninitialized_count: int
    can_change_start_date: bool
