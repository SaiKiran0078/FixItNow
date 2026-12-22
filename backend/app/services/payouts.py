"""Auditable provider payout ledger. This records operational settlement; it does not move bank funds."""
from __future__ import annotations

from ..db import Conn
from ..errors import conflict, not_found
from .providers import profile_row
from ..domain.pricing import compute_invoice


def _money_split(gross_minor: int, commission_bps: int) -> tuple[int, int]:
    fee = (gross_minor * commission_bps + 5000) // 10000
    return fee, max(0, gross_minor - fee)


def sync_for_order(conn: Conn, payment_order_id: int, commission_bps: int) -> dict | None:
    order = conn.one(
        "SELECT po.id,po.booking_id,po.amount_minor,po.status,b.provider_id,b.status AS booking_status,b.rate_minor,b.hours_worked,b.duration_hours FROM payment_orders po JOIN bookings b ON b.id=po.booking_id WHERE po.id=?",
        (payment_order_id,),
    )
    if not order or order["status"] not in ("captured", "refunded"):
        return None
    refunded = int(conn.scalar("SELECT COALESCE(SUM(amount_minor),0) FROM refund_requests WHERE payment_order_id=? AND status='processed'", (payment_order_id,)) or 0)
    outstanding = int(conn.scalar("SELECT COUNT(*) FROM refund_requests WHERE payment_order_id=? AND status IN ('requested','approved','processing')", (payment_order_id,)) or 0)
    paid_minor = int(order["amount_minor"])
    remaining_payment = max(0, paid_minor - refunded)
    invoice = compute_invoice(order["rate_minor"], order["hours_worked"] or order["duration_hours"])
    # Provider earnings are based on the service subtotal, not GST collected on the invoice.
    gross = (int(invoice["subtotalMinor"]) * remaining_payment + paid_minor // 2) // max(1, paid_minor)
    fee, net = _money_split(gross, commission_bps)
    status = "eligible" if order["booking_status"] == "completed" and not outstanding and net > 0 else "held"
    existing = conn.one("SELECT id,status FROM provider_payouts WHERE payment_order_id=?", (payment_order_id,))
    if existing:
        # Never rewrite a paid transfer. Refund creation is blocked once payment is paid out.
        if existing["status"] != "paid":
            conn.execute("UPDATE provider_payouts SET gross_minor=?,commission_bps=?,commission_minor=?,net_minor=?,status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                         (gross, commission_bps, fee, net, status, existing["id"]))
        return conn.one("SELECT * FROM provider_payouts WHERE id=?", (existing["id"],))
    payout_id = conn.insert(
        "INSERT INTO provider_payouts (payment_order_id,booking_id,provider_id,gross_minor,commission_bps,commission_minor,net_minor,status) VALUES (?,?,?,?,?,?,?,?) RETURNING id",
        (payment_order_id, order["booking_id"], order["provider_id"], gross, commission_bps, fee, net, status),
    )
    return conn.one("SELECT * FROM provider_payouts WHERE id=?", (payout_id,))


def sync_for_booking(conn: Conn, booking_id: int, commission_bps: int) -> None:
    for row in conn.query("SELECT id FROM payment_orders WHERE booking_id=? AND status='captured'", (booking_id,)):
        sync_for_order(conn, row["id"], commission_bps)


def list_for_provider(conn: Conn, user: dict) -> dict:
    profile = profile_row(conn, user)
    rows = conn.query(
        "SELECT pp.*,b.date,b.status AS booking_status,po.gateway_payment_id FROM provider_payouts pp JOIN bookings b ON b.id=pp.booking_id JOIN payment_orders po ON po.id=pp.payment_order_id WHERE pp.provider_id=? ORDER BY pp.id DESC LIMIT 100",
        (profile["id"],),
    )
    totals = {key: int(conn.scalar(f"SELECT COALESCE(SUM(net_minor),0) FROM provider_payouts WHERE provider_id=? AND status='{status}'", (profile["id"],)) or 0)
              for key, status in (("eligibleMinor", "eligible"), ("approvedMinor", "approved"), ("paidMinor", "paid"), ("heldMinor", "held"))}
    return {"totals": totals, "payouts": [_present(r) for r in rows]}


def _present(row: dict) -> dict:
    return {"id": row["id"], "bookingId": row["booking_id"], "grossMinor": row["gross_minor"],
            "commissionMinor": row["commission_minor"], "netMinor": row["net_minor"], "status": row["status"],
            "date": str(row["date"]), "transferReference": row["transfer_reference"], "adminNote": row["admin_note"],
            "paidAt": str(row["paid_at"]) if row["paid_at"] else None}


def admin_action(conn: Conn, payout_id: int, action: str, transfer_reference: str | None, note: str | None, commission_bps: int) -> dict:
    row = conn.one("SELECT pp.*,b.status AS booking_status FROM provider_payouts pp JOIN bookings b ON b.id=pp.booking_id WHERE pp.id=?", (payout_id,))
    if not row:
        raise not_found("Payout")
    if action == "approve":
        if row["status"] != "eligible" or row["net_minor"] <= 0:
            raise conflict("Only positive eligible payouts can be approved")
        changed = conn.execute("UPDATE provider_payouts SET status='approved',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='eligible' AND NOT EXISTS (SELECT 1 FROM refund_requests rr WHERE rr.payment_order_id=provider_payouts.payment_order_id AND rr.status IN ('requested','approved','processing'))", (note, payout_id))
    elif action == "mark_paid":
        if row["status"] != "approved":
            raise conflict("Approve this payout before recording an external transfer")
        if not transfer_reference:
            raise conflict("A bank or payout provider reference is required")
        changed = conn.execute("UPDATE provider_payouts SET status='paid',transfer_reference=?,admin_note=?,paid_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='approved' AND NOT EXISTS (SELECT 1 FROM refund_requests rr WHERE rr.payment_order_id=provider_payouts.payment_order_id AND rr.status IN ('requested','approved','processing'))", (transfer_reference[:120], note, payout_id))
    elif action == "hold":
        if row["status"] not in ("eligible", "approved"):
            raise conflict("Only eligible or approved payouts can be held")
        changed = conn.execute("UPDATE provider_payouts SET status='held',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status=?", (note or "Held by operations", payout_id, row["status"]))
    elif action == "release":
        if row["status"] != "held":
            raise conflict("Only held payouts can be released")
        if row["booking_status"] != "completed" or row["net_minor"] <= 0:
            raise conflict("Payout is not eligible until the booking is completed and a positive balance remains")
        open_refunds = conn.scalar("SELECT COUNT(*) FROM refund_requests WHERE payment_order_id=? AND status IN ('requested','approved','processing')", (row["payment_order_id"],))
        if open_refunds:
            raise conflict("Resolve outstanding refund requests before releasing this payout")
        changed = conn.execute("UPDATE provider_payouts SET status='eligible',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='held'", (note, payout_id))
    elif action == "mark_failed":
        if row["status"] != "approved":
            raise conflict("Only approved payouts can be marked failed")
        changed = conn.execute("UPDATE provider_payouts SET status='failed',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='approved'", (note or "External payout failed", payout_id))
    elif action == "retry":
        if row["status"] != "failed":
            raise conflict("Only failed payouts can be returned to the eligible queue")
        if row["booking_status"] != "completed" or row["net_minor"] <= 0:
            raise conflict("Payout is not eligible for retry until the booking is completed and a positive balance remains")
        open_refunds = conn.scalar("SELECT COUNT(*) FROM refund_requests WHERE payment_order_id=? AND status IN ('requested','approved','processing')", (row["payment_order_id"],))
        if open_refunds:
            raise conflict("Resolve outstanding refund requests before retrying this payout")
        changed = conn.execute("UPDATE provider_payouts SET status='eligible',transfer_reference=NULL,paid_at=NULL,admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='failed'", (note or "Returned to eligible queue after failed external transfer", payout_id))
    else:
        raise conflict("Unsupported payout action")
    if not changed:
        raise conflict("Payout changed concurrently. Refresh and retry")
    updated = conn.one("SELECT pp.*,b.date,b.status AS booking_status,po.gateway_payment_id FROM provider_payouts pp JOIN bookings b ON b.id=pp.booking_id JOIN payment_orders po ON po.id=pp.payment_order_id WHERE pp.id=?", (payout_id,))
    return {"payout": _present(updated)}
