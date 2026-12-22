"""Invoice maths in integer minor units (paise), so there are no floating-point surprises.
2 hours at Rs 499 -> subtotal 998.00, GST 179.64, total 1177.64."""
from __future__ import annotations

GST_PERCENT = 18


def gst_of(subtotal_minor: int, percent: int = GST_PERCENT) -> int:
    """Round half up (never banker's rounding) using integers only."""
    return (subtotal_minor * percent * 2 + 100) // 200


def compute_invoice(rate_minor: int, hours: int) -> dict:
    subtotal = rate_minor * hours
    gst = gst_of(subtotal)
    return {"hours": hours, "rateMinor": rate_minor, "subtotalMinor": subtotal, "gstPercent": GST_PERCENT, "gstMinor": gst, "totalMinor": subtotal + gst}


def to_minor(rupees) -> int:
    """Rupees (int, float or numeric string) -> paise, rounding half up, via Decimal so 19.99 is exactly 1999."""
    from decimal import ROUND_HALF_UP, Decimal
    return int((Decimal(str(rupees)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
