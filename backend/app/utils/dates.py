"""Datetime helpers built around naive UTC storage (SQLite/PostgreSQL friendly)."""
from __future__ import annotations

from datetime import date, datetime, timezone


def utcnow() -> datetime:
    """Current UTC time as a naive datetime (database friendly)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_date(value: datetime | date) -> date:
    return value.date() if isinstance(value, datetime) else value


def parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()
