"""Input rules shared by the request models. Messages are written for people ("Name must be at least 2 characters")."""
from __future__ import annotations

import math
import re
from datetime import date
from decimal import Decimal, InvalidOperation

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_CHARS = re.compile(r"^\+?[0-9][0-9 \-]*$")


def _missing(value, trim=True) -> bool:
    return value is None or value == "" or (trim and isinstance(value, str) and value.strip() == "")


def text(value, label, *, min=0, max=0, trim=True, required=True, default=""):
    if _missing(value, trim):
        if required:
            raise ValueError(f"{label} is required")
        return default
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    value = value.strip() if trim else value
    if min and len(value) < min:
        raise ValueError(f"{label} must be at least {min} characters")
    if max and len(value) > max:
        raise ValueError(f"{label} must be at most {max} characters")
    return value


def optional_text(value, label, *, max=0):
    return text(value, label, max=max, required=False, default=None) or None


def email(value, label="Email"):
    value = text(value, label).lower()
    if not EMAIL_RE.match(value) or len(value) > 254:
        raise ValueError(f"{label} must be a valid email address")
    return value


def phone(value, label="Mobile number", required=True):
    if _missing(value):
        if required:
            raise ValueError(f"{label} is required")
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    value = value.strip()
    digits = re.sub(r"\D", "", value)
    if not PHONE_CHARS.match(value) or not 7 <= len(digits) <= 15 or len(value) > 20:
        raise ValueError(f"{label} must have 7 to 15 digits, for example +91 98765 43210")
    return value


def integer(value, label, *, min=None, max=None, required=True, default=None):
    if _missing(value):
        if required:
            raise ValueError(f"{label} is required")
        return default
    if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()))):
        raise ValueError(f"{label} must be a whole number")
    n = int(value)
    if min is not None and n < min:
        raise ValueError(f"{label} must be at least {min}")
    if max is not None and n > max:
        raise ValueError(f"{label} must be at most {max}")
    return n


def number(value, label, *, min=None, max=None, required=True, default=None, decimals=None):
    if _missing(value):
        if required:
            raise ValueError(f"{label} is required")
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{label} must be a number")
    try:
        d = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError(f"{label} must be a number") from None
    if not d.is_finite() or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError(f"{label} must be a number")
    if decimals is not None and d != d.quantize(Decimal(1).scaleb(-decimals)):
        raise ValueError(f"{label} can have at most {decimals} decimal places")
    n = float(d)
    if min is not None and n < min:
        raise ValueError(f"{label} must be at least {min:g}")
    if max is not None and n > max:
        raise ValueError(f"{label} must be at most {max:g}")
    return n


def iso_date(value, label="Date", required=True):
    if _missing(value):
        if required:
            raise ValueError(f"{label} is required")
        return None
    try:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
            raise ValueError
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError(f"{label} must be a real date as YYYY-MM-DD") from None


def boolean(value, label, default=None):
    if value is None:
        if default is None:
            raise ValueError(f"{label} is required")
        return default
    if not isinstance(value, bool):
        raise ValueError(f"{label} must be true or false")
    return value


def one_of(value, label, values, required=True, default=None):
    if _missing(value):
        if required:
            raise ValueError(f"{label} is required")
        return default
    if value not in values:
        raise ValueError(f"{label} must be one of: {', '.join(values)}")
    return value
