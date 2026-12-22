"""Small helpers shared by the services."""
from __future__ import annotations

import re

from ..db import as_date


def is_unique_violation(exc: BaseException) -> bool:
    """True for a unique/primary-key failure on SQLite or PostgreSQL (SQLSTATE 23505), without importing a driver."""
    if getattr(exc, "sqlstate", None) == "23505":
        return True
    return "UNIQUE constraint failed" in str(exc) and type(exc).__name__ == "IntegrityError"


def like_pattern(text: str) -> str:
    """Escapes % and _ so user text is matched literally. Use with: LIKE ? ESCAPE '!'."""
    return "%" + re.sub(r"([!%_])", r"!\1", text.lower()) + "%"


def first_name_initial(name: str) -> str:
    """'Asha Menon' -> 'Asha M.' Reviews show this instead of a full name."""
    parts = name.split()
    return parts[0] if len(parts) < 2 else f"{parts[0]} {parts[-1][0].upper()}."


def iso(value) -> str | None:
    """Timestamps (datetime on PostgreSQL, text on SQLite) -> a string the client can parse."""
    if value is None:
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def day_iso(value) -> str:
    return as_date(value).isoformat()
