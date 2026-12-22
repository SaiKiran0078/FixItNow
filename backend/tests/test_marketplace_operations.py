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
from .test_api import make_provider, sign_up, book


class _Clock:
    def __call__(self):
        return NOW


@pytest.fixture()
def client(tmp_path):
    settings = replace(
        SETTINGS,
        rate_limit_max=1000,
        client_dist=tmp_path / "no-dist",
        admin_dashboard_token="admin-dashboard-token-for-tests-0123456789",
    )
    db = Database(f"sqlite:///{tmp_path / 'operations.db'}")
    with TestClient(create_app(settings, db, clock=_Clock())) as test_client:
        yield test_client


def test_saved_addresses_are_customer_owned_and_default_is_unique(client):
    customer = sign_up(client, "Address Customer", "address-customer@example.com")
    other = sign_up(client, "Other Customer", "address-other@example.com")
    payload = {"label": "Home", "address": "Flat 12, Lake View Road", "city": "Kondapur, Hyderabad", "postalCode": "500084", "landmark": "Near park", "lat": 17.46, "lng": 78.36, "isDefault": True}
    created = client.post("/api/addresses", headers=customer, json=payload)
    assert created.status_code == 201, created.text
    address_id = created.json()["address"]["id"]
    assert created.json()["address"]["isDefault"] is True
    second = {**payload, "label": "Office", "address": "Tech Park, Hyderabad", "isDefault": True}
    created2 = client.post("/api/addresses", headers=customer, json=second)
    assert created2.status_code == 201
    rows = client.get("/api/addresses", headers=customer).json()["addresses"]
    assert sum(a["isDefault"] for a in rows) == 1
    assert client.get("/api/addresses", headers=other).json()["addresses"] == []
    assert client.delete(f"/api/addresses/{address_id}", headers=other).status_code == 404
    assert client.delete(f"/api/addresses/{address_id}", headers=customer).status_code == 200


def test_booking_chat_is_available_only_after_confirmation_and_private(client):
    provider, provider_id = make_provider(client, "Chat Pro", "chat-pro@example.com")
    customer = sign_up(client, "Chat Customer", "chat-customer@example.com")
    outsider = sign_up(client, "Chat Outsider", "chat-outsider@example.com")
    booked = book(client, customer, provider_id)
    booking_id = booked.json()["booking"]["id"]
    assert client.post(f"/api/bookings/{booking_id}/conversation", headers=customer).status_code == 403
    assert client.patch(f"/api/bookings/{booking_id}/status", headers=provider, json={"action": "confirm"}).status_code == 200
    opened = client.post(f"/api/bookings/{booking_id}/conversation", headers=customer)
    assert opened.status_code == 201, opened.text
    conversation_id = opened.json()["conversationId"]
    assert client.post(f"/api/bookings/{booking_id}/conversation", headers=provider).json()["conversationId"] == conversation_id
    sent = client.post(f"/api/conversations/{conversation_id}/messages", headers=customer, json={"body": "I will be available at the apartment entrance."})
    assert sent.status_code == 201, sent.text
    assert sent.json()["message"]["mine"] is True
    provider_list = client.get("/api/conversations", headers=provider).json()["conversations"]
    assert provider_list[0]["unread"] == 1
    received = client.get(f"/api/conversations/{conversation_id}/messages", headers=provider).json()["messages"]
    assert received[0]["body"] == "I will be available at the apartment entrance."
    assert received[0]["mine"] is False
    assert client.get(f"/api/conversations/{conversation_id}/messages", headers=outsider).status_code == 404
    assert client.post(f"/api/conversations/{conversation_id}/messages", headers=outsider, json={"body": "Intrusion"}).status_code == 404


def test_admin_dashboard_requires_separate_high_entropy_token(client):
    customer = sign_up(client, "Admin Test Customer", "admin-data@example.com")
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/admin/dashboard", headers={"X-Admin-Token": "wrong"}).status_code == 403
    response = client.get("/api/admin/dashboard", headers={"X-Admin-Token": "admin-dashboard-token-for-tests-0123456789"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["overview"]["customers"] == 1
    assert data["overview"]["bookings"] == 0
    assert isinstance(data["bookings"], list)


def test_payment_order_is_not_faked_when_gateway_credentials_are_missing(client):
    provider, provider_id = make_provider(client, "Payment Pro", "payment-pro@example.com")
    customer = sign_up(client, "Payment Customer", "payment-customer@example.com")
    booked = book(client, customer, provider_id)
    booking_id = booked.json()["booking"]["id"]
    assert client.patch(f"/api/bookings/{booking_id}/status", headers=provider, json={"action": "confirm"}).status_code == 200
    response = client.post(f"/api/bookings/{booking_id}/payments/razorpay/order", headers=customer)
    assert response.status_code == 400
    assert "not configured" in response.json()["error"]["message"].lower()


def test_razorpay_webhook_verifies_hmac_and_is_idempotent(client):
    secret = "razorpay-webhook-secret-for-test-0123456789"
    client.app.state.settings = replace(client.app.state.settings, razorpay_webhook_secret=secret)
    with client.app.state.db.session() as conn:
        user_id = conn.scalar("SELECT id FROM users WHERE email='admin-data@example.com'")
        provider = conn.one("SELECT id FROM provider_profiles LIMIT 1")
        # Keep the webhook fixture independent of an external Razorpay call.
        if not user_id:
            user_id = conn.insert("INSERT INTO users (name,email,password_hash,role) VALUES ('Webhook Customer','webhook@example.com','hash','customer') RETURNING id")
        if not provider:
            provider_id = conn.insert("INSERT INTO users (name,email,password_hash,role,phone) VALUES ('Webhook Pro','webhook-pro@example.com','hash','provider','9999999999') RETURNING id")
            category_id = conn.scalar("SELECT id FROM categories LIMIT 1")
            provider_id = conn.insert("INSERT INTO provider_profiles (user_id,category_id,headline,bio,hourly_rate_minor,city,lat,lng) VALUES (?,?,?,?,?,?,?,?) RETURNING id", (provider_id,category_id,'Webhook provider headline','Service provider test bio',10000,'Hyderabad',17.4,78.4))
        booking_id = conn.insert("INSERT INTO bookings (customer_id,provider_id,date,start_hour,duration_hours,address,rate_minor,status) VALUES (?,?,?,?,?,?,?,'confirmed') RETURNING id", (user_id,provider['id'] if provider else provider_id, '2026-10-16', 11, 1, 'Test address', 10000))
        conn.insert("INSERT INTO payment_orders (booking_id,customer_id,gateway_order_id,amount_minor,currency,status) VALUES (?,?,?,?,?,'created') RETURNING id", (booking_id,user_id,'order_test_123',12345,'INR'))
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {"order_id": "order_test_123", "id": "pay_test_123", "amount": 12345, "currency": "INR"}}}}
    raw = json.dumps(payload).encode()
    signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    headers = {"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": "evt-test-1"}
    bad = client.post("/api/payments/razorpay/webhook", content=raw, headers={"X-Razorpay-Signature": "bad"})
    assert bad.status_code == 403
    first = client.post("/api/payments/razorpay/webhook", content=raw, headers=headers)
    assert first.status_code == 200 and first.json()["processed"] is True
    second = client.post("/api/payments/razorpay/webhook", content=raw, headers=headers)
    assert second.status_code == 200 and second.json()["duplicate"] is True
