"""Booking-linked dispute cases with customer/provider ownership and audited admin resolution."""
from __future__ import annotations

from ..db import Conn
from ..errors import bad_request, conflict, not_found
from .bookings import load_mine
from .notifications import notify
from .common import iso


def present(row: dict) -> dict:
    return {
        "id": row["id"], "bookingId": row["booking_id"], "status": row["status"],
        "reason": row["reason"], "description": row["description"],
        "customerName": row.get("customer_name"), "providerName": row.get("provider_name"),
        "openedBy": row.get("opened_by_name"), "resolutionNote": row["resolution_note"],
        "createdAt": iso(row["created_at"]), "updatedAt": iso(row["updated_at"]),
        "resolvedAt": iso(row["resolved_at"]),
    }


def create(conn: Conn, user: dict, booking_id: int, reason: str, description: str) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if booking["status"] not in ("confirmed", "completed"):
        raise conflict("A dispute can be opened after a booking is confirmed")
    if conn.one("SELECT id FROM service_disputes WHERE booking_id=?", (booking_id,)):
        raise conflict("A support case already exists for this booking")
    try:
        dispute_id = conn.insert(
            "INSERT INTO service_disputes (booking_id,opened_by_user_id,customer_id,provider_user_id,reason,description) VALUES (?,?,?,?,?,?) RETURNING id",
            (booking_id, user["id"], booking["customer_id"], booking["provider_user_id"], reason, description),
        )
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc) or getattr(exc, "sqlstate", None) == "23505":
            raise conflict("A support case already exists for this booking") from None
        raise
    other = booking["provider_user_id"] if role == "customer" else booking["customer_id"]
    notify(conn, other, "dispute_opened", "A service support case was opened", f"A support case was opened for booking #{booking_id}.", booking_id)
    row = conn.one("SELECT d.*,cu.name AS customer_name,pu.name AS provider_name,op.name AS opened_by_name FROM service_disputes d JOIN users cu ON cu.id=d.customer_id JOIN users pu ON pu.id=d.provider_user_id JOIN users op ON op.id=d.opened_by_user_id WHERE d.id=?", (dispute_id,))
    return {"dispute": present(row)}


def list_mine(conn: Conn, user: dict) -> dict:
    column = "customer_id" if user["role"] == "customer" else "provider_user_id"
    rows = conn.query(
        f"SELECT d.*,cu.name AS customer_name,pu.name AS provider_name,op.name AS opened_by_name FROM service_disputes d JOIN users cu ON cu.id=d.customer_id JOIN users pu ON pu.id=d.provider_user_id JOIN users op ON op.id=d.opened_by_user_id WHERE d.{column}=? ORDER BY d.id DESC",
        (user["id"],),
    )
    return {"disputes": [present(r) for r in rows]}


def get_mine(conn: Conn, user: dict, dispute_id: int) -> dict:
    column = "customer_id" if user["role"] == "customer" else "provider_user_id"
    row = conn.one(
        f"SELECT d.*,cu.name AS customer_name,pu.name AS provider_name,op.name AS opened_by_name FROM service_disputes d JOIN users cu ON cu.id=d.customer_id JOIN users pu ON pu.id=d.provider_user_id JOIN users op ON op.id=d.opened_by_user_id WHERE d.id=? AND d.{column}=?",
        (dispute_id, user["id"]),
    )
    if not row:
        raise not_found("Dispute")
    return {"dispute": present(row)}


def admin_update(conn: Conn, dispute_id: int, status: str, resolution_note: str | None, reviewer: str = "operations") -> dict:
    row = conn.one("SELECT * FROM service_disputes WHERE id=?", (dispute_id,))
    if not row:
        raise not_found("Dispute")
    if row["status"] in ("resolved_customer", "resolved_provider", "closed"):
        raise conflict("This dispute is already closed")
    if status in ("resolved_customer", "resolved_provider", "closed") and not (resolution_note or "").strip():
        raise bad_request("A resolution note is required to close a dispute")
    changed = conn.execute(
        "UPDATE service_disputes SET status=?,resolution_note=?,reviewed_by=?,updated_at=CURRENT_TIMESTAMP,resolved_at=CASE WHEN ? IN ('resolved_customer','resolved_provider','closed') THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id=? AND status=?",
        (status, resolution_note, reviewer[:80], status, dispute_id, row["status"]),
    )
    if not changed:
        raise conflict("This dispute was updated by another administrator. Refresh and retry")
    notify(conn, row["customer_id"], "dispute_updated", "Your service case was updated", f"Support case #{dispute_id} is now {status.replace('_', ' ')}.", row["booking_id"])
    notify(conn, row["provider_user_id"], "dispute_updated", "A service case was updated", f"Support case #{dispute_id} is now {status.replace('_', ' ')}.", row["booking_id"])
    result = conn.one("SELECT d.*,cu.name AS customer_name,pu.name AS provider_name,op.name AS opened_by_name FROM service_disputes d JOIN users cu ON cu.id=d.customer_id JOIN users pu ON pu.id=d.provider_user_id JOIN users op ON op.id=d.opened_by_user_id WHERE d.id=?", (dispute_id,))
    return {"dispute": present(result)}
