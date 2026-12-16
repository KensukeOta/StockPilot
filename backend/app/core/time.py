from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")


def utc_now() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(UTC)


def business_date(value: datetime) -> date:
    return as_utc(value).astimezone(JST).date()


def business_today() -> date:
    return business_date(utc_now())


def business_date_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """Convert inclusive JST dates to a half-open UTC interval."""
    if end < start:
        raise ValueError("Invalid date range")
    return (
        datetime.combine(start, time.min, JST).astimezone(UTC),
        datetime.combine(end + timedelta(days=1), time.min, JST).astimezone(UTC),
    )
