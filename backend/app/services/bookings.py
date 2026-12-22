"""Booking lifecycle: create, list, status changes, invoice. All ownership checks live here."""
from __future__ import annotations

from datetime import date

from ..db import Conn, as_date
from ..domain import flow, pricing, slots as slotlib
from ..domain.clock import Now, has_started
from ..errors import bad_request, conflict, forbidden, not_found
from . import providers
from .common import day_iso, is_unique_violation, iso
from .notifications import notify

SELECT = """
SELECT b.id, b.customer_id, b.provider_id, b.date, b.start_hour, b.duration_hours, b.address, b.notes, b.rate_minor, b.status,
       b.hours_worked, b.cancelled_by, b.cancel_reason, b.completed_at, b.created_at,
       p.user_id AS provider_user_id, pu.name AS provider_name, pu.phone AS provider_phone, p.city AS provider_city,
       cu.name AS customer_name, cu.phone AS customer_phone,
       c.name AS category_name, c.icon AS category_icon,
       r.id AS review_id, r.rating AS review_rating, r.comment AS review_comment, r.reply AS review_reply,
       (SELECT d.id FROM service_disputes d WHERE d.booking_id=b.id) AS dispute_id,
       (SELECT COUNT(*) FROM payment_orders po WHERE po.booking_id=b.id AND po.customer_id=b.customer_id AND po.status='captured') AS captured_payment_count
FROM bookings b
JOIN provider_profiles p ON p.id = b.provider_id
JOIN users pu ON pu.id = p.user_id
JOIN users cu ON cu.id = b.customer_id
JOIN categories c ON c.id = p.category_id
LEFT JOIN reviews r ON r.booking_id = b.id
"""


def present(b: dict, viewer_role: str, now: Now, cutoff: int) -> dict:
    day = as_date(b["date"])
    shared = b["status"] in ("confirmed", "completed")  # phone numbers only appear once the job is confirmed
    other_phone = b["customer_phone"] if viewer_role == "provider" else b["provider_phone"]
    out = {
        "id": b["id"], "status": b["status"], "date": day.isoformat(), "startHour": b["start_hour"], "durationHours": b["duration_hours"],
        "timeLabel": slotlib.range_label(b["start_hour"], b["duration_hours"]),
        "address": b["address"], "notes": b["notes"], "rateMinor": b["rate_minor"], "hoursWorked": b["hours_worked"],
        "providerId": b["provider_id"], "providerName": b["provider_name"], "customerName": b["customer_name"],
        "category": b["category_name"], "categoryIcon": b["category_icon"],
        "reviewed": b["review_id"] is not None, "reviewRating": b["review_rating"], "reviewComment": b["review_comment"], "reviewReply": b["review_reply"],
        "disputeId": b.get("dispute_id"), "hasCapturedPayment": int(b.get("captured_payment_count") or 0) > 0,
        "estimatedMinor": pricing.compute_invoice(b["rate_minor"], b["hours_worked"] or b["duration_hours"])["totalMinor"],
        "canComplete": b["status"] == "confirmed" and has_started(day, b["start_hour"], now),
        "canCancel": flow.can_cancel(viewer_role, b["status"], day, b["start_hour"], now, cutoff),
        "cancelledBy": b["cancelled_by"], "cancelReason": b["cancel_reason"],
        "contactPhone": (other_phone if shared else None),
        "createdAt": iso(b["created_at"]),
    }
    return out


def role_in(b: dict, user: dict) -> str | None:
    if b["customer_id"] == user["id"]:
        return "customer"
    if b["provider_user_id"] == user["id"]:
        return "provider"
    return None


def load_mine(conn: Conn, booking_id: int, user: dict) -> tuple[dict, str]:
    """A booking the caller is part of. Anyone else gets the same 404 as a missing booking."""
    b = conn.one(SELECT + " WHERE b.id = ?", (booking_id,))
    role = role_in(b, user) if b else None
    if not role:
        raise not_found("Booking")
    return b, role


def expire_stale(conn: Conn, now: Now) -> int:
    """Pending requests whose start time has passed can never be accepted. Mark them expired and free their hours."""
    ids = [r["id"] for r in conn.query(
        "SELECT id FROM bookings WHERE status = 'pending' AND (date < ? OR (date = ? AND start_hour <= ?))", (now.date, now.date, now.hour))]
    for i in ids:
        conn.execute("UPDATE bookings SET status = 'expired' WHERE id = ? AND status = 'pending'", (i,))
        conn.execute("DELETE FROM booking_slots WHERE booking_id = ?", (i,))
        b = conn.one("SELECT customer_id, date, start_hour FROM bookings WHERE id = ?", (i,))
        notify(conn, b["customer_id"], "booking_expired", "Request expired", f"Nobody confirmed your request for {day_iso(b['date'])} at {slotlib.hour_label(b['start_hour'])}.", i)
    return len(ids)


# ------------------------------------------------------------------ create

def create(conn: Conn, user: dict, now: Now, body, cutoff: int) -> dict:
    if user["role"] != "customer":
        raise forbidden("Only customers can book a service")
    if body.startHour + body.durationHours > 24:
        raise bad_request("The job would run past midnight. Choose an earlier start or a shorter duration")
    providers.check_bookable_date(body.date, now)
    if body.date == now.date and body.startHour <= now.hour:
        raise bad_request("That time has already passed")
    prov = providers._active_provider(conn, body.providerId)
    if conn.scalar("SELECT user_id FROM provider_profiles WHERE id = ?", (prov["id"],)) == user["id"]:
        raise forbidden("You cannot book yourself")
    windows, taken, off = providers.day_state(conn, prov["id"], body.date)
    if body.startHour not in slotlib.free_starts(body.date, windows, taken, now, body.durationHours, off):
        raise conflict(slotlib.why_unavailable(body.date, body.startHour, windows, taken, body.durationHours, off))
    clash = conn.scalar(
        "SELECT COUNT(*) FROM bookings WHERE customer_id = ? AND date = ? AND status IN ('pending', 'confirmed') AND start_hour < ? AND start_hour + duration_hours > ?",
        (user["id"], body.date, body.startHour + body.durationHours, body.startHour))
    if clash:
        raise conflict("You already have another booking at that time")
    try:
        bid = conn.insert(
            "INSERT INTO bookings (customer_id, provider_id, date, start_hour, duration_hours, address, notes, rate_minor) VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (user["id"], prov["id"], body.date, body.startHour, body.durationHours, body.address, body.notes, prov["hourly_rate_minor"]))
        for h in range(body.startHour, body.startHour + body.durationHours):
            conn.execute("INSERT INTO booking_slots (provider_id, date, hour, booking_id) VALUES (?, ?, ?, ?)", (prov["id"], body.date, h, bid))
    except Exception as exc:  # two customers clicked "book" at the same moment: the primary key lets only one win
        if is_unique_violation(exc):
            raise conflict("That slot was just booked by someone else") from None
        raise
    provider_user = conn.scalar("SELECT user_id FROM provider_profiles WHERE id = ?", (prov["id"],))
    notify(conn, provider_user, "booking_requested", "New booking request", f"{user['name']} requested {body.date.isoformat()} at {slotlib.hour_label(body.startHour)}.", bid)
    return {"booking": present(conn.one(SELECT + " WHERE b.id = ?", (bid,)), "customer", now, cutoff)}


# ------------------------------------------------------------------ read

def list_mine(conn: Conn, user: dict, now: Now, cutoff: int, status: str | None = None, limit: int = 100) -> dict:
    expire_stale(conn, now)
    where, args = ("p.user_id = ?" if user["role"] == "provider" else "b.customer_id = ?"), [user["id"]]
    if status == "upcoming":
        where += " AND b.status IN ('pending', 'confirmed') AND (b.date > ? OR (b.date = ? AND b.start_hour + b.duration_hours > ?))"; args += [now.date, now.date, now.hour]
    elif status == "past":
        where += " AND NOT (b.status IN ('pending', 'confirmed') AND (b.date > ? OR (b.date = ? AND b.start_hour + b.duration_hours > ?)))"; args += [now.date, now.date, now.hour]
    elif status:
        where += " AND b.status = ?"; args.append(status)
    rows = conn.query(SELECT + f" WHERE {where} ORDER BY b.date DESC, b.start_hour DESC, b.id DESC LIMIT ?", (*args, limit))
    return {"bookings": [present(b, user["role"], now, cutoff) for b in rows]}


def get(conn: Conn, user: dict, booking_id: int, now: Now, cutoff: int) -> dict:
    expire_stale(conn, now)
    b, role = load_mine(conn, booking_id, user)
    return {"booking": present(b, role, now, cutoff)}


# ------------------------------------------------------------------ status changes

_MESSAGES = {
    "confirm": ("booking_confirmed", "Booking confirmed", "{who} confirmed your booking."),
    "reject": ("booking_rejected", "Request declined", "{who} could not take your request."),
    "complete": ("booking_completed", "Job completed", "{who} marked your job completed. Your invoice is ready."),
    "cancel": ("booking_cancelled", "Booking cancelled", "{who} cancelled the booking."),
}


def act(conn: Conn, user: dict, booking_id: int, now: Now, cutoff: int, action: str, hours_worked: int | None = None, reason: str | None = None) -> dict:
    expire_stale(conn, now)
    b, role = load_mine(conn, booking_id, user)
    new_status = flow.next_status(b["status"], action, role)
    day = as_date(b["date"])
    flow.check_timing(action, role, b["status"], day, b["start_hour"], now, cutoff)
    sets, args = ["status = ?"], [new_status]
    if action == "complete":
        sets.append("hours_worked = ?"); args.append(hours_worked or b["duration_hours"])
        sets.append("completed_at = CURRENT_TIMESTAMP")
    if action == "cancel":
        sets += ["cancelled_by = ?", "cancel_reason = ?"]; args += [role, reason]
    # Compare-and-set: only change the row if its status is still what we validated against.
    changed = conn.execute(f"UPDATE bookings SET {', '.join(sets)} WHERE id = ? AND status = ?", (*args, booking_id, b["status"]))
    if not changed:
        raise conflict("This booking was just changed by someone else. Refresh and try again")
    if action == "confirm":
        from .workflows import _ensure_tracking
        _ensure_tracking(conn, booking_id, user["id"])
    elif action == "complete":
        from .workflows import complete_tracking
        complete_tracking(conn, booking_id, user["id"])
    if new_status in ("cancelled", "rejected"):
        conn.execute("DELETE FROM booking_slots WHERE booking_id = ?", (booking_id,))
    kind, title, text = _MESSAGES[action]
    me, other = (b["provider_name"], b["customer_id"]) if role == "provider" else (b["customer_name"], b["provider_user_id"])
    body = text.format(who=me) + (f" Reason: {reason}" if reason and action == "cancel" else "")
    notify(conn, other, kind, title, body, booking_id)
    return {"booking": present(conn.one(SELECT + " WHERE b.id = ?", (booking_id,)), role, now, cutoff)}


# ------------------------------------------------------------------ invoice

def invoice(conn: Conn, user: dict, booking_id: int, now: Now) -> dict:
    b, _ = load_mine(conn, booking_id, user)
    if b["status"] != "completed":
        raise conflict("An invoice is available after the job is completed")
    day = as_date(b["date"])
    return {"invoice": {
        "number": f"FIN-{b['id']:06d}", "date": day.isoformat(), "issuedOn": (iso(b["completed_at"]) or "")[:10] or day.isoformat(),
        "startHour": b["start_hour"], "timeLabel": slotlib.range_label(b["start_hour"], b["duration_hours"]),
        "customer": b["customer_name"], "provider": b["provider_name"], "providerCity": b["provider_city"],
        "service": b["category_name"], "address": b["address"],
        **pricing.compute_invoice(b["rate_minor"], b["hours_worked"] or b["duration_hours"]),
    }}
