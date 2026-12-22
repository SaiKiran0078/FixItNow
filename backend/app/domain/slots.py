"""Slot generation (pure). A provider works in one window per weekday (e.g. Monday 09:00-17:00, end exclusive).
A booking holds `duration` consecutive hours. A start hour is offered only if every hour of the job fits in the
window, is not held by another booking, is not on a day off, and has not already started."""
from __future__ import annotations

from datetime import date

from .clock import Now


def weekday_of(day: date) -> int:
    """0 = Sunday ... 6 = Saturday (the convention the API uses)."""
    return (day.weekday() + 1) % 7


def hour_label(hour: int) -> str:
    return f"{hour:02d}:00"


def range_label(start: int, duration: int = 1) -> str:
    return f"{hour_label(start)} - {hour_label(start + duration)}"


def window_for(day: date, windows: list[dict]) -> dict | None:
    wd = weekday_of(day)
    return next((w for w in windows if w["weekday"] == wd), None)


def free_starts(day: date, windows: list[dict], taken: set[int], now: Now | None = None, duration: int = 1, day_off: bool = False) -> list[int]:
    window = window_for(day, windows)
    if window is None or day_off:
        return []
    out = []
    for start in range(window["start_hour"], window["end_hour"] - duration + 1):
        if any(h in taken for h in range(start, start + duration)):
            continue
        if now is not None and now.date == day and start <= now.hour:
            continue
        out.append(start)
    return out


def why_unavailable(day: date, start: int, windows: list[dict], taken: set[int], duration: int, day_off: bool) -> str:
    """A human reason for a start hour that is not offered (the caller already checked the date is not in the past)."""
    window = window_for(day, windows)
    if day_off:
        return "The provider is not working on that day"
    if window is None:
        return "The provider does not work on that weekday"
    if start < window["start_hour"] or start + duration > window["end_hour"]:
        return f"That time is outside the provider's working hours ({range_label(window['start_hour'], window['end_hour'] - window['start_hour'])})"
    if any(h in taken for h in range(start, start + duration)):
        return "That time is no longer available"
    return "That slot is not available"


def outside_windows(bookings: list[dict], windows: list[dict]) -> list[dict]:
    """Bookings that would no longer fit inside the given working windows (used before changing someone's hours)."""
    bad = []
    for b in bookings:
        w = window_for(b["date"], windows)
        if w is None or b["start_hour"] < w["start_hour"] or b["start_hour"] + b["duration_hours"] > w["end_hour"]:
            bad.append(b)
    return bad
