from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    return datetime.now(UTC)


def parse_datetime(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        raw = value.strip()
        if raw.endswith("Z"):
            raw = f"{raw[:-1]}+00:00"
        dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def isoformat(value: str | datetime) -> str:
    return parse_datetime(value).isoformat()


def age_minutes(as_of: datetime, now: datetime | None = None) -> int:
    current = now or utc_now()
    delta = current.astimezone(UTC) - as_of.astimezone(UTC)
    return max(0, int(delta.total_seconds() // 60))
