from dataclasses import replace
import hashlib
import hmac
import json

import pytest
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from app.db import Database
from app.main import create_app
from .conftest import SETTINGS, NOW
from .test_api import book, make_provider, sign_up

ADMIN_TOKEN = "admin-operations-token-for-tests-0123456789"
WEBHOOK_SECRET = "razorpay-webhook-operations-secret-0123456789"


@pytest.fixture()
def client(tmp_path):
    settings = replace(SETTINGS, rate_limit_max=1000, client_dist=tmp_path / "no-dist", admin_dashboard_token=ADMIN_TOKEN, razorpay_webhook_secret=WEBHOOK_SECRET)
    db = Database(f"sqlite:///{tmp_path / 'ops31.db'}")
    with TestClient(create_app(settings, db, clock=lambda: NOW)) as c:
        yield c


def admin_headers():
    return {"X-Admin-Token": ADMIN_TOKEN}


def test_dispute_lifecycle_is_private_and_admin_resolvable(client):
    provider, provider_id = make_provider(client, "Dispute Pro", "dispute-pro@example.com")
    customer = sign_up(client, "Dispute Customer", "dispute-customer@example.com")
    outsider = sign_up(client, "Dispute Outsider", "dispute-outsider@example.com")
    booking = book(client, customer, provider_id).json()["booking"]
    booking_id = booking["id"]
    assert client.post(f"/api/bookings/{booking_id}/disputes", headers=customer, json={"reason": "service_quality", "description": "The requested repair was not completed as agreed."}).status_code == 409
    assert client.patch(f"/api/bookings/{booking_id}/status", headers=provider, json={"action": "confirm"}).status_code == 200
    created = client.post(f"/api/bookings/{booking_id}/disputes", headers=customer, json={"reason": "service_quality", "description": "The requested repair was not completed as agreed."})
    assert created.status_code == 201, created.text
    dispute_id = created.json()["dispute"]["id"]
    assert client.get("/api/disputes", headers=provider).json()["disputes"][0]["id"] == dispute_id
    assert client.get(f"/api/disputes/{dispute_id}", headers=outsider).status_code == 404
    assert client.post(f"/api/bookings/{booking_id}/disputes", headers=provider, json={"reason": "other", "description": "A second case should not be created for this same booking."}).status_code == 409
    assert client.get("/api/admin/disputes", headers=admin_headers()).json()["disputes"][0]["status"] == "open"
    assert client.patch(f"/api/admin/disputes/{dispute_id}", headers=admin_headers(), json={"status": "resolved_customer"}).status_code == 422
    updated = client.patch(f"/api/admin/disputes/{dispute_id}", headers=admin_headers(), json={"status": "under_review", "resolutionNote": "Reviewing the submitted evidence."})
    assert updated.status_code == 200, updated.text
    resolved = client.patch(f"/api/admin/disputes/{dispute_id}", headers=admin_headers(), json={"status": "resolved_customer", "resolutionNote": "Customer refund approved after review."})
    assert resolved.status_code == 200 and resolved.json()["dispute"]["status"] == "resolved_customer"
    assert client.patch(f"/api/admin/disputes/{dispute_id}", headers=admin_headers(), json={"status": "closed", "resolutionNote": "Duplicate follow-up"}).status_code == 409


def test_partial_refund_holds_payout_then_external_settlement_is_audited(client):
    provider, provider_id = make_provider(client, "Payout Pro", "payout-pro@example.com")
    customer = sign_up(client, "Refund Customer", "refund-customer@example.com")
    booking = book(client, customer, provider_id).json()["booking"]
    booking_id = booking["id"]
    with client.app.state.db.session() as conn:
        conn.execute("UPDATE bookings SET status='completed',hours_worked=1 WHERE id=?", (booking_id,))
        conn.insert("INSERT INTO payment_orders (booking_id,customer_id,gateway_order_id,gateway_payment_id,amount_minor,currency,status) VALUES (?,?,?,?,?,'INR','captured') RETURNING id",
                    (booking_id, int(client.get("/api/auth/me", headers=customer).json()["user"]["id"]), "order_refund_test", "pay_refund_test", 53100))
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_refund_test", "id": "pay_refund_test", "amount": 53100, "currency": "INR"}}}}
    raw = json.dumps(payload).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    webhook = client.post("/api/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": "evt_ops_capture_1"})
    assert webhook.status_code == 200 and webhook.json()["processed"] is True
    before = client.get("/api/providers/me/payouts", headers=provider)
    assert before.status_code == 200 and before.json()["payouts"][0]["status"] == "eligible"
    request = client.post(f"/api/bookings/{booking_id}/refunds", headers=customer, json={"amountMinor": 10000, "reason": "Some of the booked work was incomplete."})
    assert request.status_code == 201, request.text
    refund_id = request.json()["refund"]["id"]
    assert client.get("/api/providers/me/payouts", headers=provider).json()["payouts"][0]["status"] == "held"
    assert client.get(f"/api/bookings/{booking_id}/refunds", headers=customer).json()["refunds"][0]["id"] == refund_id
    approved = client.patch(f"/api/admin/refunds/{refund_id}", headers=admin_headers(), json={"action": "approve", "note": "Reviewed and approved."})
    assert approved.status_code == 200 and approved.json()["refund"]["status"] == "approved"
    processed = client.patch(f"/api/admin/refunds/{refund_id}", headers=admin_headers(), json={"action": "record_external", "externalReference": "EXT-REFUND-2026-0001", "note": "Manually refunded outside gateway."})
    assert processed.status_code == 200 and processed.json()["refund"]["status"] == "processed"
    payout = client.get("/api/providers/me/payouts", headers=provider).json()["payouts"][0]
    assert payout["status"] == "eligible"
    assert payout["grossMinor"] < 45000  # GST is excluded and the partial refund reduces the service subtotal
    payout_id = payout["id"]
    assert client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "approve", "note": "Reconciled."}).status_code == 200
    paid = client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "mark_paid", "transferReference": "BANK-UTR-123456", "note": "Paid via external bank transfer."})
    assert paid.status_code == 200 and paid.json()["payout"]["status"] == "paid"
    provider_payouts = client.get("/api/providers/me/payouts", headers=provider).json()
    assert provider_payouts["totals"]["paidMinor"] == paid.json()["payout"]["netMinor"]
    assert client.post(f"/api/bookings/{booking_id}/refunds", headers=customer, json={"amountMinor": 1000, "reason": "Further refund requested."}).status_code == 409
    audits = client.get("/api/admin/dashboard", headers=admin_headers()).json()["events"]
    assert any(e["action"] == "payout_mark_paid" for e in audits)
    assert any(e["action"] == "refund_record_external" for e in audits)


def test_admin_account_suspension_blocks_login_and_provider_discovery(client):
    provider, provider_id = make_provider(client, "Suspend Pro", "suspend-pro@example.com")
    suspended = client.patch(f"/api/admin/users/{client.get('/api/auth/me', headers=provider).json()['user']['id']}/status", headers=admin_headers(), json={"status": "suspended", "reason": "Under policy review."})
    assert suspended.status_code == 200, suspended.text
    assert client.get("/api/providers", params={"q": "Suspend Pro"}).json()["providers"] == []
    assert client.get("/api/auth/me", headers=provider).status_code == 401
    login = client.post("/api/auth/login", json={"email": "suspend-pro@example.com", "password": "Passw0rd!x"})
    assert login.status_code == 403
    assert client.patch(f"/api/admin/users/{suspended.json()['user']['id']}/status", headers=admin_headers(), json={"status": "active"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "suspend-pro@example.com", "password": "Passw0rd!x"}).status_code == 200


def test_admin_can_cancel_booking_and_free_provider_slot(client):
    provider, provider_id = make_provider(client, "Cancel Pro", "cancel-pro@example.com")
    customer = sign_up(client, "Cancel Customer", "cancel-customer@example.com")
    booking = book(client, customer, provider_id).json()["booking"]
    booking_id = booking["id"]
    cancelled = client.post(f"/api/admin/bookings/{booking_id}/cancel", headers=admin_headers(), json={"reason": "Professional account requires a safety review."})
    assert cancelled.status_code == 200 and cancelled.json()["booking"]["status"] == "cancelled"
    with client.app.state.db.session() as conn:
        assert conn.scalar("SELECT COUNT(*) FROM booking_slots WHERE booking_id=?", (booking_id,)) == 0
    assert client.post(f"/api/admin/bookings/{booking_id}/cancel", headers=admin_headers(), json={"reason": "Cancel again please."}).status_code == 409


def test_admin_operational_routes_require_admin_token(client):
    for path in ("/api/admin/users", "/api/admin/bookings", "/api/admin/disputes", "/api/admin/refunds", "/api/admin/payouts"):
        assert client.get(path).status_code == 403


def _capture_for_completed_booking(client, customer, provider_id, booking_id, event_suffix):
    with client.app.state.db.session() as conn:
        customer_id = int(client.get("/api/auth/me", headers=customer).json()["user"]["id"])
        conn.execute("UPDATE bookings SET status='completed',hours_worked=1 WHERE id=?", (booking_id,))
        conn.insert("INSERT INTO payment_orders (booking_id,customer_id,gateway_order_id,gateway_payment_id,amount_minor,currency,status) VALUES (?,?,?,?,?,'INR','created') RETURNING id",
                    (booking_id, customer_id, f"order_{event_suffix}", f"pay_{event_suffix}", 53100))
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": f"order_{event_suffix}", "id": f"pay_{event_suffix}", "amount": 53100, "currency": "INR"}}}}
    raw = json.dumps(payload).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    response = client.post("/api/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": f"evt_{event_suffix}"})
    assert response.status_code == 200 and response.json()["processed"] is True


def test_failed_external_payout_can_be_reconciled_and_returned_to_eligible_queue(client):
    provider, provider_id = make_provider(client, "Retry Payout Pro", "retry-payout@example.com")
    customer = sign_up(client, "Retry Payout Customer", "retry-payout-customer@example.com")
    booking_id = book(client, customer, provider_id).json()["booking"]["id"]
    _capture_for_completed_booking(client, customer, provider_id, booking_id, "retry_payout")
    payout_id = client.get("/api/providers/me/payouts", headers=provider).json()["payouts"][0]["id"]
    approved = client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "approve", "note": "Approved for settlement."})
    assert approved.status_code == 200 and approved.json()["payout"]["status"] == "approved"
    failed = client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "mark_failed", "note": "Bank transfer rejected."})
    assert failed.status_code == 200 and failed.json()["payout"]["status"] == "failed"
    retry = client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "retry", "note": "Bank details checked. Retry can be attempted."})
    assert retry.status_code == 200 and retry.json()["payout"]["status"] == "eligible"
    assert client.patch(f"/api/admin/payouts/{payout_id}", headers=admin_headers(), json={"action": "retry"}).status_code == 409


def test_gateway_refund_requires_approval_and_is_finalized_by_signed_webhook(client, monkeypatch):
    from app.services import payments as payment_service

    client.app.state.settings = replace(client.app.state.settings, razorpay_key_id="rzp_test_key", razorpay_key_secret="rzp_test_secret")
    provider, provider_id = make_provider(client, "Gateway Refund Pro", "gateway-refund-pro@example.com")
    customer = sign_up(client, "Gateway Refund Customer", "gateway-refund-customer@example.com")
    booking_id = book(client, customer, provider_id).json()["booking"]["id"]
    _capture_for_completed_booking(client, customer, provider_id, booking_id, "gateway_refund")
    requested = client.post(f"/api/bookings/{booking_id}/refunds", headers=customer, json={"amountMinor": 12000, "reason": "A portion of the service was not delivered."})
    assert requested.status_code == 201, requested.text
    refund_id = requested.json()["refund"]["id"]
    assert client.post(f"/api/admin/refunds/{refund_id}/process", headers=admin_headers()).status_code == 409
    approved = client.patch(f"/api/admin/refunds/{refund_id}", headers=admin_headers(), json={"action": "approve", "note": "Reviewed service evidence."})
    assert approved.status_code == 200
    calls = []
    def fake_gateway(settings, method, path, payload=None):
        calls.append((method, path, payload))
        return {"id": "rfnd_test_ops_31", "status": "pending", "amount": 12000}
    monkeypatch.setattr(payment_service, "_gateway_request", fake_gateway)
    sent = client.post(f"/api/admin/refunds/{refund_id}/process", headers=admin_headers())
    assert sent.status_code == 200, sent.text
    assert sent.json()["refund"]["status"] == "processing"
    assert calls and calls[0][0] == "POST" and "/payments/pay_gateway_refund/refund" in calls[0][1]
    payload = {"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_test_ops_31", "notes": {"fixitnow_refund_id": str(refund_id)}}}}}
    raw = json.dumps(payload).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    webhook = client.post("/api/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": "evt_gateway_refund_done"})
    assert webhook.status_code == 200 and webhook.json()["processed"] is True
    final = client.get(f"/api/bookings/{booking_id}/refunds", headers=customer)
    assert final.json()["refunds"][0]["status"] == "processed"


def test_admin_list_filters_return_only_matching_booking_dispute_refund_payout_and_account_rows(client):
    provider, provider_id = make_provider(client, "Filtered Ops Pro", "filtered-ops-pro@example.com")
    customer = sign_up(client, "Filtered Ops Customer", "filtered-ops-customer@example.com")
    booking_id = book(client, customer, provider_id).json()["booking"]["id"]

    pending = client.get("/api/admin/bookings?status=pending", headers=admin_headers())
    completed = client.get("/api/admin/bookings?status=completed", headers=admin_headers())
    assert pending.status_code == 200 and any(row["id"] == booking_id for row in pending.json()["bookings"])
    assert completed.status_code == 200 and all(row["id"] != booking_id for row in completed.json()["bookings"])

    provider_me = client.get("/api/auth/me", headers=provider).json()["user"]
    accounts = client.get("/api/admin/users?role=provider&status=active&q=Filtered%20Ops", headers=admin_headers())
    assert accounts.status_code == 200 and any(row["id"] == provider_me["id"] for row in accounts.json()["users"])

    _capture_for_completed_booking(client, customer, provider_id, booking_id, "admin_filter")
    opened = client.post(f"/api/bookings/{booking_id}/disputes", headers=customer,
                         json={"reason": "service_quality", "description": "The work needs an additional review from support."})
    assert opened.status_code == 201, opened.text
    refund = client.post(f"/api/bookings/{booking_id}/refunds", headers=customer,
                         json={"amountMinor": 10000, "reason": "A portion of the work was not completed."})
    assert refund.status_code == 201, refund.text

    assert len(client.get("/api/admin/disputes?status=open", headers=admin_headers()).json()["disputes"]) == 1
    assert client.get("/api/admin/disputes?status=closed", headers=admin_headers()).json()["disputes"] == []
    assert len(client.get("/api/admin/refunds?status=requested", headers=admin_headers()).json()["refunds"]) == 1
    assert client.get("/api/admin/refunds?status=processed", headers=admin_headers()).json()["refunds"] == []
    assert len(client.get("/api/admin/payouts?status=held", headers=admin_headers()).json()["payouts"]) == 1
    assert client.get("/api/admin/payouts?status=paid", headers=admin_headers()).json()["payouts"] == []
