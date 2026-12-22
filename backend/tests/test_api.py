"""HTTP-level tests through FastAPI's TestClient. Skipped automatically when fastapi/httpx are not installed
(they could not be installed in the sandbox this project was written in, so run them with `pytest` on your machine)."""
from dataclasses import replace
from datetime import timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Database  # noqa: E402
from app.domain.clock import Now  # noqa: E402
from app.main import create_app  # noqa: E402

from .conftest import NOW, SETTINGS, TODAY  # noqa: E402

PW = "Passw0rd!x"
FRI = TODAY + timedelta(days=2)
HOURS = [{"weekday": d, "startHour": 9, "endHour": 17} for d in range(1, 6)]
PROFILE = {"categorySlug": "plumber", "headline": "Expert plumber for leaks", "bio": "10 years", "hourlyRate": 450, "city": "New Delhi",
           "lat": 28.6139, "lng": 77.209, "serviceRadiusKm": 15, "experienceYears": 8, "isActive": True, "availability": HOURS}


class Clock:
    now = NOW

    def __call__(self):
        return self.now


@pytest.fixture()
def clock():
    return Clock()


@pytest.fixture()
def client(tmp_path, clock):
    settings = replace(SETTINGS, rate_limit_max=1000, client_dist=tmp_path / "no-dist")
    db = Database(f"sqlite:///{tmp_path}/api.db")
    with TestClient(create_app(settings, db, clock=clock)) as c:
        yield c


def sign_up(client, name="Asha Rao", email="asha@example.com", role="customer", phone=None):
    body = {"name": name, "email": email, "password": PW, "role": role}
    if phone or role == "provider":
        body["phone"] = phone or "9876543210"
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def make_provider(client, name="Ravi Kumar", email="ravi@example.com", **over):
    h = sign_up(client, name, email, "provider")
    r = client.put("/api/providers/me", json={**PROFILE, **over}, headers=h)
    assert r.status_code == 200, r.text
    return h, r.json()["profile"]["id"]


def book(client, h, pid, hour=10, day=FRI, **extra):
    return client.post("/api/bookings", json={"providerId": pid, "date": day.isoformat(), "startHour": hour, "address": "12 MG Road, Delhi", **extra}, headers=h)


def test_health_unknown_route_and_error_envelope(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/categories").json()["categories"][0]["slug"]
    assert client.get("/api/health").headers["Cache-Control"] == "no-store"
    csp = client.get("/api/health").headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "https://tile.openstreetmap.org" in csp
    assert "https://server.arcgisonline.com" in csp
    assert "Referrer-Policy" in client.get("/api/health").headers
    assert client.get("/api/health").headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_validation_errors_are_friendly(client):
    r = client.post("/api/auth/register", json={"name": "A", "email": "nope", "password": "short"})
    assert r.status_code == 422 and r.json()["error"]["message"] == "Name must be at least 2 characters"
    assert {d["field"] for d in r.json()["error"]["details"]} == {"name", "email", "password"}
    assert client.post("/api/auth/register", content="{oops", headers={"Content-Type": "application/json"}).status_code == 400
    assert client.post("/api/auth/register").status_code == 422
    r = client.post("/api/auth/register", json={"name": "Ravi", "email": "r@example.com", "password": PW, "role": "provider"})
    assert r.status_code == 422 and "mobile number" in r.json()["error"]["message"]
    assert client.post("/api/auth/register", json={"name": "Ravi", "email": "r@example.com", "password": PW, "role": "admin"}).status_code == 422


def test_malformed_ids_are_404_never_500(client):
    for url in ("/api/providers/abc", "/api/providers/0", "/api/providers/99999999999", "/api/bookings/abc"):
        assert client.get(url, headers=sign_up(client, email=f"x{abs(hash(url))}@example.com")).status_code == 404


def test_auth_flow_and_protection(client):
    assert client.get("/api/auth/me").status_code == 401
    h = sign_up(client)
    assert client.get("/api/auth/me", headers=h).json()["user"]["role"] == "customer"
    assert client.post("/api/auth/register", json={"name": "Asha", "email": "ASHA@example.com", "password": PW}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    token = client.post("/api/auth/login", json={"email": "asha@example.com", "password": PW}).json()["token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    for method, url in [("get", "/api/bookings"), ("post", "/api/bookings"), ("get", "/api/notifications"), ("get", "/api/favourites"), ("put", "/api/providers/me")]:
        assert getattr(client, method)(url).status_code == 401


def test_change_password_returns_new_token_and_kills_the_old_one(client):
    h = sign_up(client)
    r = client.post("/api/auth/change-password", json={"currentPassword": PW, "newPassword": "NewPassw0rd!"}, headers=h)
    assert r.status_code == 200 and r.json()["ok"] is True
    assert client.get("/api/auth/me", headers=h).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 200
    assert client.post("/api/auth/change-password", json={"currentPassword": "bad", "newPassword": "NewPassw0rd!2"}, headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 422


def test_patch_me(client):
    h = sign_up(client, phone="9000000001")
    assert client.patch("/api/auth/me", json={"name": "Asha M"}, headers=h).json()["user"]["name"] == "Asha M"
    assert client.patch("/api/auth/me", json={"phone": None}, headers=h).json()["user"]["phone"] is None
    assert client.patch("/api/auth/me", json={}, headers=h).status_code == 422
    ph = make_provider(client)[0]
    assert client.patch("/api/auth/me", json={"phone": None}, headers=ph).status_code == 400


def test_rate_limit_on_credentials(tmp_path, clock):
    settings = replace(SETTINGS, rate_limit_max=3, client_dist=tmp_path / "x")
    with TestClient(create_app(settings, Database(f"sqlite:///{tmp_path}/rl.db"), clock=clock)) as c:
        codes = [c.post("/api/auth/login", json={"email": "a@example.com", "password": "whatever1"}).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 429, 429]


def test_provider_profile_roles_and_validation(client):
    cust = sign_up(client)
    assert client.get("/api/providers/me", headers=cust).status_code == 403
    assert client.put("/api/providers/me", json=PROFILE, headers=cust).status_code == 403
    ph = sign_up(client, "Ravi", "r@example.com", "provider")
    assert client.get("/api/providers/me", headers=ph).json() == {"profile": None}
    assert client.put("/api/providers/me", json={**PROFILE, "hourlyRate": 5}, headers=ph).status_code == 422
    assert client.put("/api/providers/me", json={**PROFILE, "categorySlug": "nope"}, headers=ph).status_code == 400
    r = client.put("/api/providers/me", json=PROFILE, headers=ph)
    assert r.status_code == 200 and r.json()["profile"]["hourlyRateMinor"] == 45000


def test_search_detail_and_slots(client):
    h, pid = make_provider(client)
    make_provider(client, "Sonia Shah", "s@example.com", categorySlug="electrician", hourlyRate=550)
    r = client.get("/api/providers", params={"category": "plumber", "lat": 28.61, "lng": 77.2, "sort": "price"})
    assert [p["name"] for p in r.json()["providers"]] == ["Ravi Kumar"] and r.json()["providers"][0]["distanceKm"] >= 0
    assert r.json()["mappedTotal"] == 1
    assert client.get("/api/providers", params={"lat": 28}).status_code == 422
    assert client.get("/api/providers", params={"sort": "magic"}).status_code == 422
    assert client.get(f"/api/providers/{pid}").json()["provider"]["name"] == "Ravi Kumar"
    assert client.get("/api/providers/999").status_code == 404
    slots = client.get(f"/api/providers/{pid}/slots", params={"date": FRI.isoformat()}).json()["slots"]
    assert len(slots) == 8 and slots[0]["label"] == "09:00 - 10:00"
    assert client.get(f"/api/providers/{pid}/slots", params={"date": "2026-02-31"}).status_code == 422
    assert client.get(f"/api/providers/{pid}/slots").status_code == 422
    assert client.get(f"/api/providers/{pid}/slots", params={"date": (TODAY - timedelta(days=1)).isoformat()}).status_code == 400
    assert len(client.get(f"/api/providers/{pid}/calendar", params={"days": 7}).json()["days"]) == 7


def test_booking_lifecycle_over_http(client, clock):
    ph, pid = make_provider(client)
    ch = sign_up(client)
    r = book(client, ch, pid, notes="Tap leaking")
    assert r.status_code == 201 and r.json()["booking"]["status"] == "pending"
    bid = r.json()["booking"]["id"]
    assert book(client, sign_up(client, "Rohan", "rohan@example.com"), pid).status_code == 409  # taken
    assert book(client, ph, pid, 12).status_code == 403  # providers cannot book
    assert client.patch(f"/api/bookings/{bid}/status", json={"action": "confirm"}, headers=ch).status_code == 403
    assert client.patch(f"/api/bookings/{bid}/status", json={"action": "fly"}, headers=ch).status_code == 422
    assert client.patch(f"/api/bookings/{bid}/status", json={"action": "confirm"}, headers=ph).json()["booking"]["contactPhone"] is None  # the customer gave no number
    assert client.patch(f"/api/bookings/{bid}/status", json={"action": "complete"}, headers=ph).status_code == 409  # not started yet
    clock.now = Now(FRI, 11)
    done = client.patch(f"/api/bookings/{bid}/status", json={"action": "complete", "hoursWorked": 2}, headers=ph)
    assert done.status_code == 200 and done.json()["booking"]["status"] == "completed"
    inv = client.get(f"/api/bookings/{bid}/invoice", headers=ch).json()["invoice"]
    assert (inv["subtotalMinor"], inv["gstMinor"], inv["totalMinor"]) == (90000, 16200, 106200)
    assert client.post(f"/api/bookings/{bid}/review", json={"rating": 5, "comment": "Great"}, headers=ch).status_code == 201
    assert client.post(f"/api/bookings/{bid}/review", json={"rating": 5}, headers=ch).status_code == 409
    assert client.post(f"/api/bookings/{bid}/review", json={"rating": 9}, headers=ch).status_code == 422
    assert client.post(f"/api/bookings/{bid}/review/reply", json={"reply": "Thank you"}, headers=ph).status_code == 201
    assert client.get(f"/api/providers/{pid}").json()["reviews"][0]["reply"] == "Thank you"
    assert client.get("/api/bookings", headers=ch).json()["bookings"][0]["id"] == bid


def test_strangers_cannot_touch_someone_elses_booking(client):
    ph, pid = make_provider(client)
    ch = sign_up(client)
    bid = book(client, ch, pid).json()["booking"]["id"]
    mallory = sign_up(client, "Mallory", "m@example.com")
    other_pro = make_provider(client, "Other Pro", "o@example.com")[0]
    for h in (mallory, other_pro):
        assert client.get(f"/api/bookings/{bid}", headers=h).status_code == 404
        assert client.patch(f"/api/bookings/{bid}/status", json={"action": "cancel"}, headers=h).status_code == 404
        assert client.get(f"/api/bookings/{bid}/invoice", headers=h).status_code == 404
    assert client.get("/api/bookings", headers=mallory).json() == {"bookings": []}


def test_favourites_notifications_earnings_and_time_off(client):
    ph, pid = make_provider(client)
    ch = sign_up(client)
    assert client.put(f"/api/favourites/{pid}", headers=ch).json() == {"favourite": True}
    assert client.get("/api/providers", headers=ch).json()["providers"][0]["favourite"] is True
    assert client.get("/api/providers", params={"favourites": "true"}, headers=ch).json()["total"] == 1
    assert client.put(f"/api/favourites/{pid}", headers=ph).status_code == 403
    assert client.delete(f"/api/favourites/{pid}", headers=ch).json() == {"favourite": False}
    book(client, ch, pid)
    assert client.get("/api/notifications", headers=ph).json()["unread"] == 1
    assert client.post("/api/notifications/read", json={}, headers=ph).json() == {"unread": 0}
    assert client.get("/api/providers/me/earnings", headers=ph).json()["upcoming"]["pendingRequests"] == 1
    assert client.get("/api/providers/me/earnings", headers=ch).status_code == 403
    off = client.post("/api/providers/me/time-off", json={"date": (TODAY + timedelta(days=9)).isoformat(), "reason": "Trip"}, headers=ph)
    assert off.status_code == 201
    assert len(client.get("/api/providers/me/time-off", headers=ph).json()["timeOff"]) == 1
    assert client.delete(f"/api/providers/me/time-off/{off.json()['timeOff']['id']}", headers=ph).status_code == 204


def test_spa_fallback_serves_index_but_not_for_api(tmp_path, clock):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "a.js").write_text("1")
    settings = replace(SETTINGS, client_dist=dist)
    with TestClient(create_app(settings, Database(f"sqlite:///{tmp_path}/s.db"), clock=clock)) as c:
        assert c.get("/bookings/5/invoice").text == "<html>app</html>"
        assert c.get("/assets/a.js").text == "1"
        assert c.get("/../../etc/passwd").text == "<html>app</html>"
        assert c.get("/api/nope").json()["error"]["code"] == "NOT_FOUND"
