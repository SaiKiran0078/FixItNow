from __future__ import annotations

from ..db import Conn
from ..errors import conflict, forbidden
from .bookings import load_mine
from .common import is_unique_violation
from .notifications import notify


def add_review(conn: Conn, user: dict, booking_id: int, rating: int, comment: str | None) -> dict:
    if user["role"] != "customer":
        raise forbidden("Only customers can review a job")
    b, role = load_mine(conn, booking_id, user)
    if role != "customer":
        raise forbidden("Only the customer who booked can review this job")
    if b["status"] != "completed":
        raise conflict("You can review only completed jobs")
    if b["review_id"]:
        raise conflict("You already reviewed this job")
    try:
        rid = conn.insert("INSERT INTO reviews (booking_id, customer_id, provider_id, rating, comment) VALUES (?, ?, ?, ?, ?) RETURNING id", (b["id"], user["id"], b["provider_id"], rating, comment))
    except Exception as exc:  # double-click or two tabs: booking_id is unique, so the second insert fails
        if is_unique_violation(exc):
            raise conflict("You already reviewed this job") from None
        raise
    notify(conn, b["provider_user_id"], "review_received", f"New {rating}-star review", comment, b["id"])
    return {"review": {"id": rid, "rating": rating, "comment": comment}}


def reply(conn: Conn, user: dict, booking_id: int, text: str) -> dict:
    """A provider answers a review of their own job, once."""
    b, role = load_mine(conn, booking_id, user)
    if role != "provider":
        raise forbidden("Only the provider can reply to this review")
    if not b["review_id"]:
        raise conflict("This job has no review to reply to")
    if b["review_reply"]:
        raise conflict("You already replied to this review")
    changed = conn.execute("UPDATE reviews SET reply = ?, replied_at = CURRENT_TIMESTAMP WHERE id = ? AND reply IS NULL", (text, b["review_id"]))
    if not changed:
        raise conflict("You already replied to this review")
    notify(conn, b["customer_id"], "review_reply", f"{b['provider_name']} replied to your review", text, b["id"])
    return {"ok": True}
