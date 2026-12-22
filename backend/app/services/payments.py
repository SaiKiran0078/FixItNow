"""Razorpay order and webhook integration. Live payment is disabled until server credentials exist."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request

from ..db import Conn
from ..domain.pricing import compute_invoice
from ..errors import bad_request, conflict, forbidden, not_found, unprocessable
from .bookings import load_mine
from . import payouts
from .notifications import notify


def _gateway_request(settings, method: str, path: str, payload: dict | None = None):
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise bad_request("Online payments are not configured yet. The administrator must add Razorpay sandbox credentials.")
    auth = base64.b64encode(f"{settings.razorpay_key_id}:{settings.razorpay_key_secret}".encode()).decode()
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        f"https://api.razorpay.com/v1{path}", data=data, method=method,
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read(500).decode("utf-8", "replace")
        raise bad_request(f"Payment gateway rejected the request ({exc.code}). Check the Razorpay configuration.") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise bad_request("The payment gateway is temporarily unavailable. Please try again.") from None


def list_for_booking(conn: Conn, user: dict, booking_id: int) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if role != "customer":
        raise forbidden("Only the customer can view payment records")
    rows = conn.query("SELECT id,amount_minor,currency,status,created_at,updated_at FROM payment_orders WHERE booking_id=? AND customer_id=? ORDER BY id DESC", (booking_id, user["id"]))
    return {"payments": [{"id": r["id"], "amountMinor": r["amount_minor"], "currency": r["currency"], "status": r["status"], "createdAt": str(r["created_at"]), "updatedAt": str(r["updated_at"])} for r in rows]}


def create_order(conn: Conn, user: dict, booking_id: int, settings) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if role != "customer":
        raise forbidden("Only the customer can pay for this booking")
    if booking["status"] not in ("confirmed", "completed"):
        raise conflict("Payment is available after the professional confirms the booking")
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise bad_request("Online payments are not configured. Ask the administrator to configure Razorpay sandbox credentials.")
    already_paid = conn.one("SELECT id FROM payment_orders WHERE booking_id=? AND customer_id=? AND status='captured' LIMIT 1", (booking_id, user["id"]))
    if already_paid:
        raise conflict("This booking already has a captured payment")
    estimate = compute_invoice(booking["rate_minor"], booking.get("hours_worked") or booking["duration_hours"])
    amount_minor = int(estimate["totalMinor"])
    if amount_minor < 100:
        raise unprocessable("Payment amount is below the gateway minimum")
    prior = conn.one("SELECT gateway_order_id,amount_minor,status FROM payment_orders WHERE booking_id=? AND customer_id=? AND status IN ('created','authorized') ORDER BY id DESC LIMIT 1", (booking_id, user["id"]))
    if prior and prior["amount_minor"] == amount_minor:
        return {"keyId": settings.razorpay_key_id, "orderId": prior["gateway_order_id"], "amount": amount_minor, "currency": "INR", "bookingId": booking_id}
    receipt = f"fixitnow-{booking_id}-{int(time.time())}"[:40]
    gateway = _gateway_request(settings, "POST", "/orders", {"amount": amount_minor, "currency": "INR", "receipt": receipt, "notes": {"booking_id": str(booking_id)}})
    gateway_order_id = gateway.get("id")
    if not gateway_order_id or int(gateway.get("amount", 0)) != amount_minor or gateway.get("currency") != "INR":
        raise bad_request("Payment gateway returned an invalid order response")
    conn.insert(
        "INSERT INTO payment_orders (booking_id,customer_id,gateway_order_id,amount_minor,currency,status) VALUES (?,?,?,?,?,'created') RETURNING id",
        (booking_id, user["id"], gateway_order_id, amount_minor, "INR"),
    )
    return {"keyId": settings.razorpay_key_id, "orderId": gateway_order_id, "amount": amount_minor, "currency": "INR", "bookingId": booking_id}


def verify_checkout(conn: Conn, user: dict, body, settings) -> dict:
    if not settings.razorpay_key_secret:
        raise bad_request("Payment verification is not configured")
    order = conn.one("SELECT * FROM payment_orders WHERE gateway_order_id=? AND customer_id=?", (body.orderId, user["id"]))
    if not order:
        raise not_found("Payment order")
    expected = hmac.new(settings.razorpay_key_secret.encode(), f"{body.orderId}|{body.paymentId}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, body.signature):
        raise forbidden("Payment signature is invalid")
    conn.execute("UPDATE payment_orders SET gateway_payment_id=?,status='authorized',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('created','authorized')", (body.paymentId, order["id"]))
    return {"verified": True, "status": "authorized", "message": "Payment signature verified. Final settlement is confirmed by the payment gateway webhook."}


def list_refunds_for_booking(conn: Conn, user: dict, booking_id: int) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if role != "customer":
        raise forbidden("Only the customer can view refund requests")
    rows = conn.query("SELECT id,amount_minor,reason,status,gateway_refund_id,external_reference,admin_note,created_at,updated_at,processed_at FROM refund_requests WHERE booking_id=? AND customer_id=? ORDER BY id DESC", (booking_id, user["id"]))
    return {"refunds": [_refund_present(r) for r in rows]}


def _refund_present(row: dict) -> dict:
    return {"id": row["id"], "amountMinor": row["amount_minor"], "reason": row["reason"], "status": row["status"],
            "gatewayRefundId": row["gateway_refund_id"], "externalReference": row["external_reference"],
            "adminNote": row["admin_note"], "createdAt": str(row["created_at"]), "updatedAt": str(row["updated_at"]),
            "processedAt": str(row["processed_at"]) if row["processed_at"] else None}


def request_refund(conn: Conn, user: dict, booking_id: int, amount_minor: int, reason: str, commission_bps: int) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if role != "customer":
        raise forbidden("Only the customer can request a refund")
    if booking["status"] not in ("cancelled", "completed"):
        raise conflict("A refund can be requested after a booking is cancelled or completed")
    payment = conn.one("SELECT * FROM payment_orders WHERE booking_id=? AND customer_id=? AND status='captured' ORDER BY id DESC LIMIT 1", (booking_id, user["id"]))
    if not payment or not payment.get("gateway_payment_id"):
        raise conflict("There is no captured payment available to refund")
    payout = conn.one("SELECT status FROM provider_payouts WHERE payment_order_id=?", (payment["id"],))
    if payout and payout["status"] == "paid":
        raise conflict("The professional payout has already been recorded as paid. Contact support for a manual transfer reversal review")
    if payout and payout["status"] in ("eligible", "approved"):
        conn.execute("UPDATE provider_payouts SET status='held',admin_note='Held while a refund request is reviewed',updated_at=CURRENT_TIMESTAMP WHERE payment_order_id=? AND status IN ('eligible','approved')", (payment["id"],))
    reserved = int(conn.scalar("SELECT COALESCE(SUM(amount_minor),0) FROM refund_requests WHERE payment_order_id=? AND status IN ('requested','approved','processing','processed')", (payment["id"],)) or 0)
    remaining = int(payment["amount_minor"]) - reserved
    if amount_minor > remaining:
        raise conflict(f"The maximum refundable balance is {remaining} paise")
    refund_id = conn.insert("INSERT INTO refund_requests (payment_order_id,booking_id,customer_id,amount_minor,reason,status) VALUES (?,?,?,?,?,'requested') RETURNING id",
                            (payment["id"], booking_id, user["id"], amount_minor, reason))
    payouts.sync_for_order(conn, payment["id"], commission_bps)
    notify(conn, booking["provider_user_id"], "refund_requested", "A refund was requested", f"A refund request was opened for booking #{booking_id}.", booking_id)
    row = conn.one("SELECT * FROM refund_requests WHERE id=?", (refund_id,))
    return {"refund": _refund_present(row), "remainingRefundableMinor": remaining - amount_minor}


def process_refund_gateway(conn: Conn, refund_id: int, settings, commission_bps: int) -> dict:
    refund = conn.one("SELECT rr.*,po.gateway_payment_id,po.amount_minor AS paid_minor,po.status AS payment_status FROM refund_requests rr JOIN payment_orders po ON po.id=rr.payment_order_id WHERE rr.id=?", (refund_id,))
    if not refund:
        raise not_found("Refund request")
    if refund["status"] == "processing" and refund["gateway_refund_id"]:
        return {"refund": _refund_present(refund), "alreadyProcessing": True}
    if refund["status"] != "approved":
        raise conflict("Only approved refund requests can be sent to Razorpay")
    if refund["payment_status"] != "captured" or not refund["gateway_payment_id"]:
        raise conflict("The related payment is not in a captured state")
    payout = conn.one("SELECT status FROM provider_payouts WHERE payment_order_id=?", (refund["payment_order_id"],))
    if payout and payout["status"] == "paid":
        raise conflict("The related professional payout is already recorded as paid; review a transfer reversal before refunding")
    if not settings.razorpay_key_id or not settings.razorpay_key_secret:
        raise bad_request("Razorpay server credentials are not configured")
    changed = conn.execute("UPDATE refund_requests SET status='processing',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='approved'", (refund_id,))
    if not changed:
        raise conflict("This refund request is being processed by another administrator")
    gateway = _gateway_request(settings, "POST", f"/payments/{refund['gateway_payment_id']}/refund",
                               {"amount": int(refund["amount_minor"]), "receipt": f"fixitnow-refund-{refund_id}",
                                "notes": {"fixitnow_refund_id": str(refund_id), "booking_id": str(refund["booking_id"])}})
    gateway_refund_id = gateway.get("id")
    if not gateway_refund_id:
        raise bad_request("Razorpay returned a refund response without an id")
    gateway_status = gateway.get("status") or "created"
    status = "processed" if gateway_status == "processed" else "processing"
    conn.execute("UPDATE refund_requests SET gateway_refund_id=?,status=?,updated_at=CURRENT_TIMESTAMP,processed_at=CASE WHEN ?='processed' THEN CURRENT_TIMESTAMP ELSE processed_at END WHERE id=?",
                 (gateway_refund_id, status, status, refund_id))
    _sync_payment_refunded_status(conn, refund["payment_order_id"])
    payouts.sync_for_order(conn, refund["payment_order_id"], commission_bps)
    result = conn.one("SELECT * FROM refund_requests WHERE id=?", (refund_id,))
    return {"refund": _refund_present(result), "gatewayStatus": gateway_status}


def _sync_payment_refunded_status(conn: Conn, payment_order_id: int) -> None:
    order = conn.one("SELECT amount_minor,status FROM payment_orders WHERE id=?", (payment_order_id,))
    if not order:
        return
    total = int(conn.scalar("SELECT COALESCE(SUM(amount_minor),0) FROM refund_requests WHERE payment_order_id=? AND status='processed'", (payment_order_id,)) or 0)
    if total >= int(order["amount_minor"]):
        conn.execute("UPDATE payment_orders SET status='refunded',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('captured','authorized')", (payment_order_id,))
    elif order["status"] == "refunded":
        conn.execute("UPDATE payment_orders SET status='captured',updated_at=CURRENT_TIMESTAMP WHERE id=?", (payment_order_id,))


def handle_webhook(conn: Conn, raw_body: bytes, signature: str | None, event_id: str | None, settings) -> dict:
    secret = settings.razorpay_webhook_secret
    if not secret:
        raise bad_request("Payment webhook is not configured")
    if not signature:
        raise forbidden("Missing payment webhook signature")
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise forbidden("Payment webhook signature is invalid")
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise bad_request("Invalid webhook payload") from None
    event = str(payload.get("event") or "")
    event_payload = payload.get("payload") or {}
    entity_key = "refund" if event.startswith("refund.") else "payment"
    entity = ((event_payload.get(entity_key) or {}).get("entity") or {})
    order_id = entity.get("order_id")
    payment_id = entity.get("id") if event.startswith("payment.") else entity.get("payment_id")
    if event_id:
        try:
            conn.insert("INSERT INTO payment_webhook_events (event_id,event_type) VALUES (?,?) RETURNING id", (event_id[:100], event[:80]))
        except Exception as exc:
            # Replayed gateway events must be idempotent.
            if "UNIQUE constraint failed" in str(exc) or getattr(exc, "sqlstate", None) == "23505":
                return {"received": True, "processed": True, "duplicate": True}
            raise
    mapping = {"payment.authorized": "authorized", "payment.captured": "captured", "payment.failed": "failed"}
    status = mapping.get(event)
    if event in ("refund.processed", "refund.failed"):
        refund_id = ((entity.get("notes") or {}).get("fixitnow_refund_id"))
        if refund_id:
            try:
                refund_id = int(refund_id)
            except (TypeError, ValueError):
                refund_id = None
        target_status = "processed" if event == "refund.processed" else "failed"
        if refund_id:
            changed = conn.execute("UPDATE refund_requests SET status=?,gateway_refund_id=COALESCE(?,gateway_refund_id),updated_at=CURRENT_TIMESTAMP,processed_at=CASE WHEN ?='processed' THEN CURRENT_TIMESTAMP ELSE processed_at END WHERE id=? AND status IN ('processing','approved')",
                                   (target_status, entity.get("id"), target_status, refund_id))
            row = conn.one("SELECT payment_order_id FROM refund_requests WHERE id=?", (refund_id,))
        else:
            changed = conn.execute("UPDATE refund_requests SET status=?,updated_at=CURRENT_TIMESTAMP,processed_at=CASE WHEN ?='processed' THEN CURRENT_TIMESTAMP ELSE processed_at END WHERE gateway_refund_id=? AND status='processing'",
                                   (target_status, target_status, entity.get("id")))
            row = conn.one("SELECT payment_order_id FROM refund_requests WHERE gateway_refund_id=?", (entity.get("id"),))
        if row:
            _sync_payment_refunded_status(conn, row["payment_order_id"])
            payouts.sync_for_order(conn, row["payment_order_id"], settings.platform_commission_bps)
            if target_status == "processed":
                refund_info = conn.one("SELECT booking_id,customer_id,amount_minor FROM refund_requests WHERE id=?", (refund_id,)) if refund_id else conn.one("SELECT booking_id,customer_id,amount_minor FROM refund_requests WHERE gateway_refund_id=?", (entity.get("id"),))
                if refund_info:
                    notify(conn, refund_info["customer_id"], "refund_processed", "Refund processed", f"Your refund of {refund_info['amount_minor']} paise for booking #{refund_info['booking_id']} has been processed.", refund_info["booking_id"])
        return {"received": True, "processed": bool(changed)}
    if status and order_id:
        amount = entity.get("amount")
        currency = entity.get("currency") or "INR"
        if amount is None:
            return {"received": True, "processed": False}
        changed = conn.execute("UPDATE payment_orders SET status=?,gateway_payment_id=COALESCE(?,gateway_payment_id),updated_at=CURRENT_TIMESTAMP WHERE gateway_order_id=? AND amount_minor=? AND currency=? AND status<>'refunded'", (status, payment_id, order_id, int(amount), currency))
        order = conn.one("SELECT id FROM payment_orders WHERE gateway_order_id=?", (order_id,))
        if changed and status == "captured" and order:
            payouts.sync_for_order(conn, order["id"], settings.platform_commission_bps)
        return {"received": True, "processed": bool(changed)}
    return {"received": True, "processed": False}


def admin_refund_action(conn: Conn, refund_id: int, action: str, note: str | None, external_reference: str | None, commission_bps: int) -> dict:
    row = conn.one("SELECT * FROM refund_requests WHERE id=?", (refund_id,))
    if not row:
        raise not_found("Refund request")
    if action == "approve":
        if row["status"] != "requested":
            raise conflict("Only requested refunds can be approved")
        changed = conn.execute("UPDATE refund_requests SET status='approved',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='requested'", (note, refund_id))
    elif action == "reject":
        if row["status"] not in ("requested", "approved"):
            raise conflict("Only unprocessed refund requests can be rejected")
        changed = conn.execute("UPDATE refund_requests SET status='rejected',admin_note=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('requested','approved')", (note or "Rejected by operations", refund_id))
    elif action == "record_external":
        if row["status"] != "approved":
            raise conflict("Approve the refund before recording an external refund")
        if not external_reference:
            raise bad_request("An external refund reference is required")
        changed = conn.execute("UPDATE refund_requests SET status='processed',external_reference=?,admin_note=?,processed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='approved'",
                               (external_reference[:120], note or "Recorded as externally processed by administrator", refund_id))
    else:
        raise conflict("Unsupported refund action")
    if not changed:
        raise conflict("Refund request changed concurrently. Refresh and retry")
    if action == "record_external":
        _sync_payment_refunded_status(conn, row["payment_order_id"])
    payouts.sync_for_order(conn, row["payment_order_id"], commission_bps)
    updated = conn.one("SELECT * FROM refund_requests WHERE id=?", (refund_id,))
    return {"refund": _refund_present(updated)}
