"""Operational admin queries and guarded actions. Every mutating action is audited by the route layer."""
from __future__ import annotations

from ..db import Conn
from ..errors import conflict, not_found
from .common import iso, like_pattern
from .notifications import notify
from . import disputes as dispute_service, payouts as payout_service, payments as payment_service


def overview(conn: Conn):
    counts = {
        "customers": int(conn.scalar("SELECT COUNT(*) FROM users WHERE role='customer'") or 0),
        "professionals": int(conn.scalar("SELECT COUNT(*) FROM users WHERE role='provider'") or 0),
        "activeProfessionals": int(conn.scalar("SELECT COUNT(*) FROM provider_profiles p WHERE p.is_active=TRUE AND NOT EXISTS (SELECT 1 FROM admin_account_controls ac WHERE ac.user_id=p.user_id AND ac.status='suspended')") or 0),
        "suspendedAccounts": int(conn.scalar("SELECT COUNT(*) FROM admin_account_controls WHERE status='suspended'") or 0),
        "bookings": int(conn.scalar("SELECT COUNT(*) FROM bookings") or 0),
        "pendingBookings": int(conn.scalar("SELECT COUNT(*) FROM bookings WHERE status='pending'") or 0),
        "confirmedBookings": int(conn.scalar("SELECT COUNT(*) FROM bookings WHERE status='confirmed'") or 0),
        "completedBookings": int(conn.scalar("SELECT COUNT(*) FROM bookings WHERE status='completed'") or 0),
        "cancelledBookings": int(conn.scalar("SELECT COUNT(*) FROM bookings WHERE status IN ('cancelled','rejected','expired')") or 0),
        "quoteRequests": int(conn.scalar("SELECT COUNT(*) FROM quote_requests") or 0),
        "openQuoteRequests": int(conn.scalar("SELECT COUNT(*) FROM quote_requests WHERE status='open'") or 0),
        "pendingVerifications": int(conn.scalar("SELECT COUNT(*) FROM provider_verifications WHERE status='pending'") or 0),
        "openDisputes": int(conn.scalar("SELECT COUNT(*) FROM service_disputes WHERE status IN ('open','under_review')") or 0),
        "pendingRefunds": int(conn.scalar("SELECT COUNT(*) FROM refund_requests WHERE status IN ('requested','approved','processing')") or 0),
        "eligiblePayouts": int(conn.scalar("SELECT COUNT(*) FROM provider_payouts WHERE status='eligible'") or 0),
    }
    revenue = conn.one("SELECT COALESCE(SUM(rate_minor * COALESCE(hours_worked,duration_hours)),0) AS billed_minor FROM bookings WHERE status='completed'") or {"billed_minor": 0}
    counts["completedBilledMinor"] = int(revenue["billed_minor"] or 0)
    counts["capturedPaymentsMinor"] = int(conn.scalar("SELECT COALESCE(SUM(amount_minor),0) FROM payment_orders WHERE status IN ('captured','refunded')") or 0)
    counts["processedRefundsMinor"] = int(conn.scalar("SELECT COALESCE(SUM(amount_minor),0) FROM refund_requests WHERE status='processed'") or 0)
    counts["paidPayoutsMinor"] = int(conn.scalar("SELECT COALESCE(SUM(net_minor),0) FROM provider_payouts WHERE status='paid'") or 0)
    return {"overview": counts}


def recent_bookings(conn: Conn, limit: int = 50):
    rows = conn.query(
        "SELECT b.id,b.status,b.date,b.start_hour,b.rate_minor,b.customer_id,cu.name AS customer_name,p.user_id AS provider_user_id,pu.name AS provider_name,c.name AS category "
        "FROM bookings b JOIN users cu ON cu.id=b.customer_id JOIN provider_profiles p ON p.id=b.provider_id "
        "JOIN users pu ON pu.id=p.user_id JOIN categories c ON c.id=p.category_id ORDER BY b.id DESC LIMIT ?", (limit,))
    return {"bookings": [{"id": r["id"], "status": r["status"], "date": str(r["date"]), "startHour": r["start_hour"],
                          "rateMinor": r["rate_minor"], "customer": r["customer_name"], "professional": r["provider_name"], "category": r["category"]} for r in rows]}


def audit_log(conn: Conn, limit: int = 100):
    rows = conn.query("SELECT id,action,subject_type,subject_id,note,created_at FROM admin_audit_logs ORDER BY id DESC LIMIT ?", (limit,))
    return {"events": [{"id": r["id"], "action": r["action"], "subjectType": r["subject_type"], "subjectId": r["subject_id"], "note": r["note"], "createdAt": iso(r["created_at"])} for r in rows]}


def list_users(conn: Conn, query: str | None = None, role: str | None = None, status: str | None = None, limit: int = 100):
    where, args = ["1=1"], []
    if query:
        pattern = like_pattern(query)
        where.append("(LOWER(u.name) LIKE ? ESCAPE '!' OR LOWER(u.email) LIKE ? ESCAPE '!')")
        args.extend([pattern, pattern])
    if role in ("customer", "provider"):
        where.append("u.role=?"); args.append(role)
    if status in ("active", "suspended"):
        where.append("COALESCE(ac.status,'active')=?"); args.append(status)
    rows = conn.query("SELECT u.id,u.name,u.email,u.phone,u.role,u.created_at,COALESCE(ac.status,'active') AS account_status,ac.reason,p.is_active AS provider_active FROM users u LEFT JOIN admin_account_controls ac ON ac.user_id=u.id LEFT JOIN provider_profiles p ON p.user_id=u.id WHERE " + " AND ".join(where) + " ORDER BY u.id DESC LIMIT ?", (*args, limit))
    return {"users": [{"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"], "role": r["role"],
                       "status": r["account_status"], "reason": r["reason"], "providerActive": bool(r["provider_active"]) if r["provider_active"] is not None else None,
                       "createdAt": iso(r["created_at"])} for r in rows]}


def set_user_status(conn: Conn, user_id: int, status: str, reason: str | None):
    user = conn.one("SELECT id,role FROM users WHERE id=?", (user_id,))
    if not user:
        raise not_found("User")
    conn.execute("INSERT INTO admin_account_controls (user_id,status,reason,updated_at) VALUES (?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(user_id) DO UPDATE SET status=excluded.status,reason=excluded.reason,updated_at=CURRENT_TIMESTAMP", (user_id, status, reason))
    return {"user": {"id": user_id, "status": status, "reason": reason}}


def list_bookings(conn: Conn, status: str | None = None, limit: int = 100):
    where, args = [], []
    allowed = ("pending", "confirmed", "completed", "cancelled", "rejected", "expired")
    if status in allowed:
        where.append("b.status=?"); args.append(status)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    rows = conn.query("SELECT b.id,b.status,b.date,b.start_hour,b.duration_hours,b.address,b.rate_minor,cu.id AS customer_id,cu.name AS customer_name,pu.id AS provider_user_id,pu.name AS provider_name,c.name AS category FROM bookings b JOIN users cu ON cu.id=b.customer_id JOIN provider_profiles p ON p.id=b.provider_id JOIN users pu ON pu.id=p.user_id JOIN categories c ON c.id=p.category_id" + clause + " ORDER BY b.id DESC LIMIT ?", (*args, limit))
    return {"bookings": [{"id": r["id"], "status": r["status"], "date": str(r["date"]), "startHour": r["start_hour"], "durationHours": r["duration_hours"],
                          "address": r["address"], "rateMinor": r["rate_minor"], "customerId": r["customer_id"], "customer": r["customer_name"],
                          "providerUserId": r["provider_user_id"], "professional": r["provider_name"], "category": r["category"]} for r in rows]}


def cancel_booking(conn: Conn, booking_id: int, note: str):
    row = conn.one("SELECT b.id,b.status,b.customer_id,p.user_id AS provider_user_id FROM bookings b JOIN provider_profiles p ON p.id=b.provider_id WHERE b.id=?", (booking_id,))
    if not row:
        raise not_found("Booking")
    if row["status"] not in ("pending", "confirmed"):
        raise conflict("Only pending or confirmed bookings can be cancelled by operations")
    changed = conn.execute("UPDATE bookings SET status='cancelled',cancelled_by='admin',cancel_reason=?,completed_at=NULL WHERE id=? AND status=?", (note[:300], booking_id, row["status"]))
    if not changed:
        raise conflict("Booking changed concurrently. Refresh and retry")
    conn.execute("DELETE FROM booking_slots WHERE booking_id=?", (booking_id,))
    notify(conn, row["customer_id"], "booking_cancelled", "Booking cancelled by support", f"Support cancelled booking #{booking_id}: {note[:180]}", booking_id)
    notify(conn, row["provider_user_id"], "booking_cancelled", "Booking cancelled by support", f"Support cancelled booking #{booking_id}: {note[:180]}", booking_id)
    return {"booking": {"id": booking_id, "status": "cancelled"}}


def list_disputes(conn: Conn, status: str | None = None, limit: int = 100):
    where, args = [], []
    if status in ("open", "under_review", "resolved_customer", "resolved_provider", "closed"):
        where.append("d.status=?"); args.append(status)
    clause = " WHERE " + " AND ".join(where) if where else ""
    rows = conn.query("SELECT d.*,cu.name AS customer_name,pu.name AS provider_name,op.name AS opened_by_name FROM service_disputes d JOIN users cu ON cu.id=d.customer_id JOIN users pu ON pu.id=d.provider_user_id JOIN users op ON op.id=d.opened_by_user_id" + clause + " ORDER BY d.id DESC LIMIT ?", (*args, limit))
    return {"disputes": [dispute_service.present(r) for r in rows]}


def update_dispute(conn: Conn, dispute_id: int, status: str, note: str, reviewer: str = "operations"):
    return dispute_service.admin_update(conn, dispute_id, status, note, reviewer)


def list_refunds(conn: Conn, status: str | None = None, limit: int = 100):
    where, args = [], []
    if status in ("requested", "approved", "processing", "processed", "rejected", "failed"):
        where.append("rr.status=?"); args.append(status)
    clause = " WHERE " + " AND ".join(where) if where else ""
    rows = conn.query("SELECT rr.*,cu.name AS customer_name,b.status AS booking_status FROM refund_requests rr JOIN users cu ON cu.id=rr.customer_id JOIN bookings b ON b.id=rr.booking_id" + clause + " ORDER BY rr.id DESC LIMIT ?", (*args, limit))
    return {"refunds": [{"id": r["id"], "bookingId": r["booking_id"], "customer": r["customer_name"], "bookingStatus": r["booking_status"],
                         "amountMinor": r["amount_minor"], "reason": r["reason"], "status": r["status"], "gatewayRefundId": r["gateway_refund_id"],
                         "externalReference": r["external_reference"], "adminNote": r["admin_note"], "createdAt": iso(r["created_at"])} for r in rows]}


def list_payouts(conn: Conn, status: str | None = None, limit: int = 100):
    where, args = [], []
    if status in ("held", "eligible", "approved", "paid", "failed"):
        where.append("pp.status=?"); args.append(status)
    clause = " WHERE " + " AND ".join(where) if where else ""
    rows = conn.query("SELECT pp.*,b.date,pu.name AS provider_name,pu.email AS provider_email,cu.name AS customer_name FROM provider_payouts pp JOIN bookings b ON b.id=pp.booking_id JOIN provider_profiles p ON p.id=pp.provider_id JOIN users pu ON pu.id=p.user_id JOIN users cu ON cu.id=b.customer_id" + clause + " ORDER BY pp.id DESC LIMIT ?", (*args, limit))
    return {"payouts": [{"id": r["id"], "bookingId": r["booking_id"], "date": str(r["date"]), "provider": r["provider_name"], "providerEmail": r["provider_email"],
                         "customer": r["customer_name"], "grossMinor": r["gross_minor"], "commissionMinor": r["commission_minor"], "netMinor": r["net_minor"],
                         "commissionBps": r["commission_bps"], "status": r["status"], "transferReference": r["transfer_reference"], "adminNote": r["admin_note"]} for r in rows]}


def action_payout(conn: Conn, payout_id: int, action: str, transfer_reference: str | None, note: str | None, commission_bps: int):
    return payout_service.admin_action(conn, payout_id, action, transfer_reference, note, commission_bps)


def action_refund(conn: Conn, refund_id: int, action: str, note: str | None, external_reference: str | None, commission_bps: int):
    return payment_service.admin_refund_action(conn, refund_id, action, note, external_reference, commission_bps)
