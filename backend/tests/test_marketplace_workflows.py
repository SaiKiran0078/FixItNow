from dataclasses import replace
from datetime import timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from app.db import Database
from app.domain.clock import Now
from app.main import create_app
from .conftest import SETTINGS, TODAY, NOW
from .test_api import PROFILE, PW, book, make_provider, sign_up

FRI = TODAY + timedelta(days=2)


class _Clock:
    def __call__(self):
        return NOW


@pytest.fixture()
def client(tmp_path):
    token = "review-token-for-fixitnow-test-0123456789"
    settings = replace(SETTINGS, rate_limit_max=1000, client_dist=tmp_path / "no-dist", admin_review_token=token)
    db = Database(f"sqlite:///{tmp_path}/workflows.db")
    with TestClient(create_app(settings, db, clock=_Clock())) as test_client:
        yield test_client



def test_quote_request_provider_offer_and_customer_accept(client):
    customer = sign_up(client, "Customer One", "quote-customer@example.com")
    provider, pid = make_provider(client, "Pro One", "quote-provider@example.com")
    response = client.post("/api/quote-requests", headers=customer, json={
        "categorySlug": "plumber", "title": "Repair leaking kitchen sink",
        "description": "The kitchen sink pipe has been leaking under the cabinet for two days.",
        "address": "12 MG Road, Delhi", "city": "New Delhi", "lat": 28.61, "lng": 77.20,
    })
    assert response.status_code == 201, response.text
    request_id = response.json()["request"]["id"]
    # Only matching-category providers can quote; customers cannot submit offers.
    provider_list_item = client.get("/api/quote-requests", headers=provider).json()["requests"][0]
    assert provider_list_item["id"] == request_id
    assert provider_list_item["address"] == "Full service address is shared after quote acceptance"
    assert provider_list_item["lat"] is None and provider_list_item["lng"] is None
    provider_detail = client.get(f"/api/quote-requests/{request_id}", headers=provider).json()["request"]
    assert provider_detail["address"] == "Full service address is shared after quote acceptance"
    assert provider_detail["lat"] is None and provider_detail["lng"] is None
    assert client.post(f"/api/quote-requests/{request_id}/quotes", headers=customer, json={"amount": 2500, "message": "I can inspect and repair the leaking pipe.", "estimatedDays": 1}).status_code == 403
    offer = client.post(f"/api/quote-requests/{request_id}/quotes", headers=provider, json={"amount": 2500.50, "message": "I can inspect and repair the leaking pipe.", "estimatedDays": 2})
    assert offer.status_code == 201, offer.text
    quote_id = offer.json()["quote"]["id"]
    assert offer.json()["quote"]["amountMinor"] == 250050
    assert client.post(f"/api/quote-requests/{request_id}/quotes", headers=provider, json={"amount": 2600, "message": "Another duplicate quote attempt.", "estimatedDays": 1}).status_code == 409
    accepted = client.post(f"/api/quote-requests/{request_id}/quotes/{quote_id}/accept", headers=customer)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["request"]["status"] == "awarded"
    assert accepted.json()["request"]["quotes"][0]["status"] == "accepted"
    awarded_provider_detail = client.get(f"/api/quote-requests/{request_id}", headers=provider).json()["request"]
    assert awarded_provider_detail["address"] == "12 MG Road, Delhi"
    assert awarded_provider_detail["lat"] == 28.61 and awarded_provider_detail["lng"] == 77.20
    # Provider cannot inspect another customer's private quote request.
    assert client.get(f"/api/quote-requests/{request_id}", headers=sign_up(client, "Other Pro", "other@example.com", "provider")).status_code == 404


def test_quote_request_validation_and_cancel(client):
    customer = sign_up(client, "Customer Two", "quote-customer2@example.com")
    bad = client.post("/api/quote-requests", headers=customer, json={"categorySlug": "plumber", "title": "Leak", "description": "Short", "address": "12 MG Road", "city": "Delhi"})
    assert bad.status_code == 422
    made = client.post("/api/quote-requests", headers=customer, json={
        "categorySlug": "plumber", "title": "Bathroom tap replacement",
        "description": "Replace the bathroom tap and check the water pressure around the sink.",
        "address": "12 MG Road, Delhi", "city": "New Delhi",
    })
    assert made.status_code == 201
    rid = made.json()["request"]["id"]
    assert client.post(f"/api/quote-requests/{rid}/cancel", headers=customer).json()["request"]["status"] == "cancelled"
    assert client.post(f"/api/quote-requests/{rid}/cancel", headers=customer).status_code == 409


def test_tracking_is_private_and_location_is_opt_in(client):
    provider, pid = make_provider(client, "Tracking Pro", "tracking-pro@example.com")
    customer = sign_up(client, "Tracking Customer", "tracking-customer@example.com")
    booking_response = book(client, customer, pid)
    assert booking_response.status_code == 201
    booking_id = booking_response.json()["booking"]["id"]
    assert client.get(f"/api/bookings/{booking_id}/tracking", headers=customer).json()["tracking"]["stage"] == "awaiting_confirmation"
    assert client.patch(f"/api/bookings/{booking_id}/tracking", headers=customer, json={"stage": "on_the_way"}).status_code == 403
    assert client.patch(f"/api/bookings/{booking_id}/status", headers=provider, json={"action": "confirm"}).status_code == 200
    assert client.get(f"/api/bookings/{booking_id}/tracking", headers=customer).json()["tracking"]["stage"] == "confirmed"
    move = client.patch(f"/api/bookings/{booking_id}/tracking", headers=provider, json={"stage": "on_the_way", "note": "Leaving now"})
    assert move.status_code == 200, move.text
    assert move.json()["tracking"]["stage"] == "on_the_way"
    share = client.patch(f"/api/bookings/{booking_id}/tracking", headers=provider, json={"shareLocation": True, "lat": 28.6139, "lng": 77.209})
    assert share.status_code == 200, share.text
    visible = client.get(f"/api/bookings/{booking_id}/tracking", headers=customer).json()["tracking"]
    assert visible["shareLocation"] is True and visible["lat"] == 28.6139
    # Customer visibility expires if the provider's GPS feed stops refreshing.
    from datetime import datetime, timezone
    stale_at = (datetime.now(timezone.utc) - timedelta(minutes=2)).replace(tzinfo=None).isoformat(sep=" ")
    with client.app.state.db.session() as conn:
        conn.execute("UPDATE booking_tracking SET location_updated_at=? WHERE booking_id=?", (stale_at, booking_id))
    stale = client.get(f"/api/bookings/{booking_id}/tracking", headers=customer).json()["tracking"]
    assert stale["shareLocation"] is False and stale["lat"] is None
    stopped = client.patch(f"/api/bookings/{booking_id}/tracking", headers=provider, json={"shareLocation": False})
    assert stopped.status_code == 200
    hidden = client.get(f"/api/bookings/{booking_id}/tracking", headers=customer).json()["tracking"]
    assert hidden["lat"] is None and hidden["lng"] is None and hidden["shareLocation"] is False
    assert client.get(f"/api/bookings/{booking_id}/tracking", headers=sign_up(client, "Outsider", "outsider@example.com")).status_code == 404


def test_provider_verification_requires_review_token_and_only_reviewer_can_badge(client, tmp_path):
    provider, pid = make_provider(client, "Verification Pro", "verification-pro@example.com")
    submitted = client.post("/api/providers/me/verification", headers=provider, json={
        "identityDocumentType": "driving_licence", "identityName": "Verification Pro",
        "certificateTitle": "Electrical Safety Certificate", "certificateIssuer": "State Technical Board",
        "experienceYears": 5, "portfolioUrl": "https://example.com/portfolio",
    })
    assert submitted.status_code == 201, submitted.text
    assert submitted.json()["verification"]["status"] == "pending"
    assert client.get("/api/admin/verifications/pending").status_code == 403
    public = client.get("/api/providers", params={"category": "plumber"}).json()["providers"][0]
    assert public["verificationStatus"] == "pending" and public["verified"] is False

    token = "review-token-for-fixitnow-test-0123456789"
    assert client.get("/api/admin/verifications/pending", headers={"X-Review-Token": "wrong"}).status_code == 403
    queue = client.get("/api/admin/verifications/pending", headers={"X-Review-Token": token})
    assert queue.status_code == 200 and queue.json()["verifications"][0]["providerId"] == pid
    verification_id = submitted.json()["verification"]["id"]
    reviewed = client.patch(f"/api/admin/verifications/{verification_id}", headers={"X-Review-Token": token}, json={"status": "verified", "reviewNote": "Identity and credentials checked offline."})
    assert reviewed.status_code == 200 and reviewed.json()["verification"]["status"] == "verified"
    public = client.get("/api/providers", params={"category": "plumber"}).json()["providers"][0]
    assert public["verified"] is True


def test_photo_validation_rejects_fake_image_payload(client):
    customer = sign_up(client, "Photo Customer", "photo-customer@example.com")
    bad = client.post("/api/quote-requests", headers=customer, json={
        "categorySlug": "plumber", "title": "Please fix a leaking kitchen pipe",
        "description": "A visible leak is coming from the pipe below my kitchen sink.",
        "address": "12 MG Road, Delhi", "city": "New Delhi",
        "photos": [{"filename": "photo.png", "contentType": "image/png", "dataBase64": "aGVsbG8gd29ybGQ="}],
    })
    assert bad.status_code == 422
