"""Calendar helpers (pure, no database). "Today" and "the current hour" are always evaluated in the BUSINESS time zone,
never the server's, so a UTC server and a customer in India agree about which slots are already in the past."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

MAX_ADVANCE_DAYS = 60


@dataclass(frozen=True)
class Now:
    date: date
    hour: int  # 0..23

    def hours_until(self, day: date, hour: int) -> int:
        """Whole hours from now until `hour:00` on `day` (negative once it has started)."""
        return (day - self.date).days * 24 + hour - self.hour


def now_in(timezone: str, at: datetime | None = None) -> Now:
    local = (at or datetime.now(ZoneInfo("UTC"))).astimezone(ZoneInfo(timezone))
    return Now(local.date(), local.hour)


def horizon(now: Now) -> date:
    """The last day a customer may book."""
    return now.date + timedelta(days=MAX_ADVANCE_DAYS)


def has_started(day: date, hour: int, now: Now) -> bool:
    return now.hours_until(day, hour) <= 0


def default_clock(timezone: str):
    """A function returning the current Now in `timezone`. Tests pass their own fixed clock instead."""
    return lambda: now_in(timezone)
