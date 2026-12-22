"""Builders that go through the real services, so tests exercise the same paths as the API."""
from app import schemas
from app.services import accounts, bookings, providers

from .conftest import NOW, SETTINGS

CUTOFF = 2


def make_user(conn, name="Asha Rao", email=None, role="customer", phone="9000000001"):
    email = email or f"{name.split()[0].lower()}{conn.scalar('SELECT COUNT(*) FROM users')}@example.com"
    out = accounts.register(conn, SETTINGS, name, email, "Passw0rd!x", role, phone)
    return out["user"]


def profile_body(**over):
    data = {"categorySlug": "plumber", "headline": "Expert plumber for leaks", "bio": "10 years", "hourlyRate": 500, "city": "New Delhi",
            "lat": 28.6139, "lng": 77.209, "serviceRadiusKm": 15, "experienceYears": 8, "isActive": True,
            "availability": [{"weekday": d, "startHour": 9, "endHour": 17} for d in range(1, 6)]}
    data.update(over)
    return schemas.ProfileIn(**data)


def make_provider(conn, name="Ravi Kumar", email=None, **over):
    user = make_user(conn, name, email, "provider", "9876543210")
    pid = providers.save_profile(conn, user, NOW, profile_body(**over))["profile"]["id"]
    return user, pid


def booking_body(provider_id, day, hour=11, duration=1, address="12 MG Road, Delhi", notes=None):
    return schemas.BookingIn(providerId=provider_id, date=day.isoformat(), startHour=hour, durationHours=duration, address=address, notes=notes)


def book(conn, customer, provider_id, day, hour=11, duration=1, now=NOW, **kw):
    return bookings.create(conn, customer, now, booking_body(provider_id, day, hour, duration, **kw), CUTOFF)["booking"]


def act(conn, user, booking_id, action, now=NOW, **kw):
    return bookings.act(conn, user, booking_id, now, CUTOFF, action, **kw)["booking"]
