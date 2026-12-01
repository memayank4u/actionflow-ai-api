from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize DB datetimes (naive from MySQL or aware from Postgres) to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_iana_timezone(tz_name: str) -> str:
    """Validate an IANA timezone identifier, raising ValueError if unknown."""
    try:
        ZoneInfo(tz_name)
        return tz_name
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ValueError(f"Unknown IANA timezone: {tz_name}") from exc


def current_date_in_timezone(tz_name: str) -> date:
    """Return today's local date in the user's IANA timezone."""
    tz = ZoneInfo(validate_iana_timezone(tz_name))
    return datetime.now(tz).date()
