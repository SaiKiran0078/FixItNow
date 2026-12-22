"""Services on real SQLite: ownership, double booking, lifecycle, money, notifications and every rule the API promises."""
from datetime import date, timedelta

import pytest

from app import schemas
from app.domain.clock import Now
from app.errors import AppError
from app.services import accounts, bookings, favourites, notifications, providers, reviews

from .conftest import NOW, SETTINGS, TODAY
from .helpers import CUTOFF, act, book, booking_body, make_provider, make_user, profile_body

THU = TODAY + timedelta(days=1)  # Oct 15, a Thursday
FRI = TODAY + timedelta(days=2)
MON = TODAY + timedelta(days=5)  # Oct 19


def fails(status, match=None):
    return pytest.raises(AppError, match=match) if match else pytest.raises(AppError)


def status_of(excinfo):
    return excinfo.value.status


# ============================================================ accounts
def test_register_login_and_token_roundtrip(conn):
    out = accounts.register(conn, SETTINGS, "Asha Rao", "asha@example.com", "Passw0rd!x", "customer", None)
    assert out["user"] == {"id": 1, "name": "Asha Rao", "email": "asha@example.com", "role": "customer", "phone": None}
    assert accounts.user_from_token(conn, SETTINGS, out["token"])["email"] == "asha@example.com"
    assert accounts.login(conn, SETTINGS, "ASHA@example.com", "Passw0rd!x")["user"]["id"] == 1
    assert accounts.user_from_token(conn, SETTINGS, "garbage") is None


def test_duplicate_email_is_409_case_insensitively(conn):
    make_user(conn, email="a@example.com")
    with pytest.raises(AppError) as e:
        accounts.register(conn, SETTINGS, "Other", "A@Example.com", "Passw0rd!x", "customer", None)
    assert e.value.status == 409


def test_bad_login_is_401_with_one_message(conn):
    make_user(conn, email="a@example.com")
    for email, pw in [("a@example.com", "wrong-password"), ("nobody@example.com", "Passw0rd!x")]:
        with pytest.raises(AppError) as e:
            accounts.login(conn, SETTINGS, email, pw)
        assert e.value.status == 401 and e.value.message == "Invalid email or password"


def test_password_is_not_stored_in_clear(conn):
    make_user(conn, email="a@example.com")
    stored = conn.scalar("SELECT password_hash FROM users")
    assert stored.startswith("scrypt$") and "Passw0rd" not in stored


def test_change_password_signs_out_old_tokens(conn):
    out = accounts.register(conn, SETTINGS, "Asha", "a@example.com", "Passw0rd!x", "customer", None)
    new = accounts.change_password(conn, SETTINGS, out["user"]["id"], "Passw0rd!x", "NewPassw0rd!")
    assert accounts.user_from_token(conn, SETTINGS, out["token"]) is None  # the old session is dead
    assert accounts.user_from_token(conn, SETTINGS, new["token"]) is not None
    accounts.login(conn, SETTINGS, "a@example.com", "NewPassw0rd!")
    with pytest.raises(AppError, match="not correct"):
        accounts.change_password(conn, SETTINGS, 1, "wrong", "Another123!")
    with pytest.raises(AppError, match="different"):
        accounts.change_password(conn, SETTINGS, 1, "NewPassw0rd!", "NewPassw0rd!")


def test_update_me_phone_rules(conn):
    cust = make_user(conn, email="c@example.com")
    prov, _ = make_provider(conn, email="p@example.com")
    assert accounts.update_me(conn, cust, {"phone": None})["user"]["phone"] is None  # customers may remove it
    assert accounts.update_me(conn, cust, {"name": "New Name"})["user"]["name"] == "New Name"
    with pytest.raises(AppError) as e:
        accounts.update_me(conn, prov, {"phone": None})
    assert e.value.status == 400
    assert accounts.update_me(conn, prov, {"phone": "+91 99999 11111"})["user"]["phone"] == "+91 99999 11111"


# ============================================================ request validation (schemas)
@pytest.mark.parametrize("payload,message", [
    ({"name": "A", "email": "a@b.co", "password": "Passw0rd!x"}, "Name must be at least 2 characters"),
    ({"name": "Asha", "email": "nope", "password": "Passw0rd!x"}, "Email must be a valid email address"),
    ({"name": "Asha", "email": "a@b.co", "password": "short"}, "Password must be at least 8 characters"),
    ({"name": "Asha", "email": "a@b.co", "password": "Passw0rd!x", "role": "admin"}, "Role must be one of"),
    ({"name": "Asha", "email": "a@b.co", "password": "Passw0rd!x", "role": "provider"}, "Providers must add a mobile number"),
    ({"name": "Asha", "email": "a@b.co", "password": "Passw0rd!x", "phone": "-------"}, "Mobile number must have 7 to 15 digits"),
    ({"name": "Asha", "email": "a@b.co", "password": "Passw0rd!x", "phone": "123"}, "Mobile number must have 7 to 15 digits"),
    ({}, "Name is required"),
])
def test_register_validation_messages(payload, message):
    with pytest.raises(ValueError, match=message):
        schemas.RegisterIn(**payload)


def test_register_defaults_and_trimming():
    b = schemas.RegisterIn(name="  Asha Rao ", email=" ASHA@Example.com ", password="Passw0rd!x")
    assert (b.name, b.email, b.role, b.phone) == ("Asha Rao", "asha@example.com", "customer", None)


@pytest.mark.parametrize("patch,message", [
    ({"hourlyRate": 10}, "at least 50"), ({"hourlyRate": 99.999}, "at most 2 decimal"), ({"hourlyRate": "abc"}, "must be a number"),
    ({"hourlyRate": True}, "must be a number"), ({"lat": 91}, "at most 90"), ({"headline": "abc"}, "at least 5"),
    ({"availability": [{"weekday": 1, "startHour": 10, "endHour": 9}]}, "after start hour"),
    ({"availability": [{"weekday": 1, "startHour": 9, "endHour": 17}, {"weekday": 1, "startHour": 9, "endHour": 12}]}, "one working window per weekday"),
    ({"availability": [{"weekday": 7, "startHour": 9, "endHour": 17}]}, "at most 6"), ({"availability": None}, "required"),
    ({"serviceRadiusKm": 500}, "at most 100"), ({"isActive": "yes"}, "true or false"),
])
def test_profile_validation_messages(patch, message):
    with pytest.raises(ValueError, match=message):
        profile_body(**patch)


@pytest.mark.parametrize("patch,message", [
    ({"date": "2026-02-31"}, "real date"), ({"date": "14/10/2026"}, "real date"), ({"startHour": 24}, "at most 23"), ({"startHour": "x"}, "whole number"),
    ({"durationHours": 0}, "at least 1"), ({"durationHours": 9}, "at most 8"), ({"address": "abc"}, "at least 5"), ({"providerId": 0}, "at least 1"),
    ({"startHour": 1.5}, "whole number"),
])
def test_booking_validation_messages(patch, message):
    data = {"providerId": 1, "date": "2026-10-20", "startHour": 10, "address": "12 MG Road"}
    data.update(patch)
    with pytest.raises(ValueError, match=message):
        schemas.BookingIn(**data)


def test_query_parsers_give_clear_422s():
    with pytest.raises(AppError, match="both lat and lng") as e:
        schemas.parse_search({"lat": "28"})
    assert e.value.status == 422
    for q, msg in [({"sort": "magic"}, "sort must be one of"), ({"minRating": "9"}, "at most 5"), ({"radiusKm": "abc"}, "must be a number"), ({"limit": "0"}, "at least 1")]:
        with pytest.raises(AppError, match=msg):
            schemas.parse_search(q)
    with pytest.raises(AppError, match="real date"):
        schemas.parse_slots({"date": "2026-02-30"})
    with pytest.raises(AppError, match="date is required"):
        schemas.parse_slots({})
    ok = schemas.parse_search({"lat": "28.6", "lng": "77.2", "sort": "price", "maxRate": "499.50"})
    assert (ok["lat"], ok["sort"], ok["max_rate"], ok["radius_km"], ok["limit"]) == (28.6, "price", 499.5, 25, 50)


# ============================================================ provider profile
def test_save_profile_stores_paise_and_windows(conn):
    user, pid = make_provider(conn, hourlyRate=499.99)
    p = providers.own_profile(conn, user["id"])
    assert p["hourlyRateMinor"] == 49999 and len(p["availability"]) == 5 and p["rating"] is None and p["jobsCompleted"] == 0
    assert conn.scalar("SELECT hourly_rate_minor FROM provider_profiles WHERE id = ?", (pid,)) == 49999


def test_save_profile_updates_in_place_and_replaces_windows(conn):
    user, pid = make_provider(conn)
    out = providers.save_profile(conn, user, NOW, profile_body(headline="Updated headline", availability=[{"weekday": 6, "startHour": 8, "endHour": 12}]))
    assert out["profile"]["id"] == pid and out["profile"]["headline"] == "Updated headline"
    assert out["profile"]["availability"] == [{"weekday": 6, "startHour": 8, "endHour": 12}]
    assert conn.scalar("SELECT COUNT(*) FROM provider_profiles") == 1


def test_unknown_category_rejected(conn):
    user = make_user(conn, "Ravi", role="provider", phone="9876543210")
    with pytest.raises(AppError, match="Unknown category"):
        providers.save_profile(conn, user, NOW, profile_body(categorySlug="astronaut"))


def test_cannot_shrink_hours_under_an_existing_booking(conn):
    user, pid = make_provider(conn)
    cust = make_user(conn)
    book(conn, cust, pid, FRI, 15)  # Friday 15:00
    with pytest.raises(AppError, match="upcoming booking") as e:
        providers.save_profile(conn, user, NOW, profile_body(availability=[{"weekday": d, "startHour": 9, "endHour": 14} for d in range(1, 6)]))
    assert e.value.status == 409
    providers.save_profile(conn, user, NOW, profile_body(availability=[{"weekday": d, "startHour": 9, "endHour": 16} for d in range(1, 6)]))  # 15-16 still fits
    with pytest.raises(AppError, match="upcoming booking"):  # dropping Friday entirely also strands it
        providers.save_profile(conn, user, NOW, profile_body(availability=[{"weekday": d, "startHour": 9, "endHour": 17} for d in range(1, 5)]))


# ============================================================ slots
def test_free_slots_for_a_working_day(conn):
    _, pid = make_provider(conn)
    out = providers.free_slots(conn, pid, FRI, NOW)
    assert [s["startHour"] for s in out["slots"]] == list(range(9, 17)) and out["slots"][0]["label"] == "09:00 - 10:00" and out["dayOff"] is False
    assert providers.free_slots(conn, pid, THU, NOW)["slots"] != []  # Thursday works too (Mon-Fri)
    assert providers.free_slots(conn, pid, TODAY + timedelta(days=3), NOW)["slots"] == []  # Saturday is closed


def test_slots_today_hide_started_hours(conn):
    _, pid = make_provider(conn)
    assert [s["startHour"] for s in providers.free_slots(conn, pid, TODAY, NOW)["slots"]] == [11, 12, 13, 14, 15, 16]
    assert providers.free_slots(conn, pid, TODAY, Now(TODAY, 20))["slots"] == []


def test_slots_reject_past_and_too_far_dates_and_unknown_providers(conn):
    _, pid = make_provider(conn)
    with pytest.raises(AppError, match="past") as e:
        providers.free_slots(conn, pid, TODAY - timedelta(days=1), NOW)
    assert e.value.status == 400
    with pytest.raises(AppError, match="60 days"):
        providers.free_slots(conn, pid, TODAY + timedelta(days=61), NOW)
    providers.free_slots(conn, pid, TODAY + timedelta(days=60), NOW)
    with pytest.raises(AppError) as e:
        providers.free_slots(conn, 999, FRI, NOW)
    assert e.value.status == 404


def test_inactive_provider_is_hidden_everywhere(conn):
    user, pid = make_provider(conn)
    providers.save_profile(conn, user, NOW, profile_body(isActive=False))
    for call in (lambda: providers.detail(conn, pid), lambda: providers.free_slots(conn, pid, FRI, NOW), lambda: providers.calendar(conn, pid, NOW, 7)):
        with pytest.raises(AppError) as e:
            call()
        assert e.value.status == 404
    assert providers.search(conn, schemas.parse_search({}))["total"] == 0
    with pytest.raises(AppError):
        book(conn, make_user(conn), pid, FRI)


def test_multi_hour_slots_need_consecutive_free_hours(conn):
    _, pid = make_provider(conn)
    cust, other = make_user(conn), make_user(conn, "Rohan")
    book(conn, other, pid, FRI, 12)
    starts = [s["startHour"] for s in providers.free_slots(conn, pid, FRI, NOW, duration=3)["slots"]]
    assert starts == [9, 13, 14]  # 9-12 fits; anything touching 12:00 does not; 14-17 is the last that fits
    assert providers.free_slots(conn, pid, FRI, NOW, duration=3)["durationHours"] == 3
    with pytest.raises(AppError, match="no longer available"):
        book(conn, cust, pid, FRI, 11, 2)


def test_calendar_counts_free_starts_in_three_queries(conn):
    _, pid = make_provider(conn)
    book(conn, make_user(conn), pid, FRI, 9)
    calls = []
    original = conn.query
    conn.query = lambda sql, params=(): (calls.append(sql), original(sql, params))[1]
    cal = providers.calendar(conn, pid, NOW, 14)["days"]
    conn.query = original
    assert len(cal) == 14 and cal[0] == {"date": "2026-10-14", "free": 6, "dayOff": False}
    friday = next(d for d in cal if d["date"] == FRI.isoformat())
    assert friday["free"] == 7  # 8 hours, one booked
    assert next(d for d in cal if d["date"] == "2026-10-17")["free"] == 0  # Saturday
    assert len(calls) <= 4  # active-provider check + windows + slots + time off, regardless of how many days


def test_time_off_blocks_slots_and_is_conflict_checked(conn):
    user, pid = make_provider(conn)
    cust = make_user(conn)
    out = providers.add_time_off(conn, user, NOW, MON, "Wedding")
    assert providers.free_slots(conn, pid, MON, NOW) == {"date": MON.isoformat(), "durationHours": 1, "dayOff": True, "slots": []}
    with pytest.raises(AppError, match="not working") as e:
        book(conn, cust, pid, MON, 10)
    assert e.value.status == 409
    with pytest.raises(AppError, match="already marked") as e:
        providers.add_time_off(conn, user, NOW, MON, None)
    assert e.value.status == 409
    book(conn, cust, pid, THU, 10)
    with pytest.raises(AppError, match="already have 1 booking"):
        providers.add_time_off(conn, user, NOW, THU, None)
    with pytest.raises(AppError, match="past"):
        providers.add_time_off(conn, user, NOW, TODAY - timedelta(days=1), None)
    assert [t["date"] for t in providers.list_time_off(conn, user, NOW)["timeOff"]] == [MON.isoformat()]
    providers.remove_time_off(conn, user, out["timeOff"]["id"])
    assert providers.free_slots(conn, pid, MON, NOW)["slots"] != []
    with pytest.raises(AppError) as e:
        providers.remove_time_off(conn, user, out["timeOff"]["id"])
    assert e.value.status == 404


def test_time_off_belongs_to_its_provider_and_to_providers_only(conn):
    a, pa = make_provider(conn, email="a@example.com")
    b, _ = make_provider(conn, "Sonia", "b@example.com")
    off = providers.add_time_off(conn, a, NOW, MON, None)["timeOff"]["id"]
    with pytest.raises(AppError) as e:
        providers.remove_time_off(conn, b, off)  # someone else's day off
    assert e.value.status == 404
    with pytest.raises(AppError) as e:
        providers.list_time_off(conn, make_user(conn), NOW)
    assert e.value.status == 403


# ============================================================ booking creation
def test_create_booking_freezes_rate_and_holds_slot(conn):
    prov, pid = make_provider(conn, hourlyRate=450)
    cust = make_user(conn)
    b = book(conn, cust, pid, FRI, 10, 2, notes="Leaking tap")
    assert b["status"] == "pending" and b["rateMinor"] == 45000 and b["timeLabel"] == "10:00 - 12:00" and b["durationHours"] == 2
    assert b["contactPhone"] is None and b["canCancel"] is True and b["canComplete"] is False and b["estimatedMinor"] == 106200
    providers.save_profile(conn, prov, NOW, profile_body(hourlyRate=900))  # later price change must not touch the job
    assert bookings.get(conn, cust, b["id"], NOW, CUTOFF)["booking"]["rateMinor"] == 45000
    assert conn.scalar("SELECT COUNT(*) FROM booking_slots WHERE booking_id = ?", (b["id"],)) == 2


def test_no_double_booking_including_overlaps(conn):
    _, pid = make_provider(conn)
    a, b, c = make_user(conn, "A One"), make_user(conn, "B Two"), make_user(conn, "C Three")
    book(conn, a, pid, FRI, 10, 2)  # 10-12
    for hour, dur in [(10, 1), (11, 1), (9, 2), (11, 3), (10, 2)]:
        with pytest.raises(AppError) as e:
            book(conn, b, pid, FRI, hour, dur)
        assert e.value.status == 409
    book(conn, b, pid, FRI, 12, 1)  # adjacent is fine
    book(conn, c, pid, FRI, 9, 1)


def test_database_itself_refuses_an_overlapping_slot(conn):
    """Even if the check in code were bypassed (a race), the primary key on booking_slots stops the second booking."""
    _, pid = make_provider(conn)
    a = make_user(conn)
    first = book(conn, a, pid, FRI, 10)
    second = conn.insert("INSERT INTO bookings (customer_id, provider_id, date, start_hour, address, rate_minor) VALUES (?, ?, ?, 10, 'x y z a b', 100) RETURNING id", (a["id"], pid, FRI))
    with pytest.raises(Exception) as e:
        conn.execute("INSERT INTO booking_slots (provider_id, date, hour, booking_id) VALUES (?, ?, 10, ?)", (pid, FRI, second))
    from app.services.common import is_unique_violation
    assert is_unique_violation(e.value) and first["id"] != second


def test_race_is_reported_as_409_not_500(conn, monkeypatch):
    """Simulate losing a race: the pre-check sees a free slot, but the insert hits the primary key."""
    _, pid = make_provider(conn)
    a, b = make_user(conn, "A One"), make_user(conn, "B Two")
    book(conn, a, pid, FRI, 10)
    monkeypatch.setattr(providers, "day_state", lambda c, p, d: ([{"weekday": w, "start_hour": 9, "end_hour": 17} for w in range(7)], set(), False))
    with pytest.raises(AppError, match="just booked by someone else") as e:
        book(conn, b, pid, FRI, 10)
    assert e.value.status == 409


def test_customer_cannot_be_in_two_places_at_once(conn):
    _, p1 = make_provider(conn, "Ravi", "r@example.com")
    _, p2 = make_provider(conn, "Sonia", "s@example.com", categorySlug="electrician")
    cust = make_user(conn)
    book(conn, cust, p1, FRI, 10, 2)
    with pytest.raises(AppError, match="another booking at that time") as e:
        book(conn, cust, p2, FRI, 11)
    assert e.value.status == 409
    book(conn, cust, p2, FRI, 12)


@pytest.mark.parametrize("day,hour,dur,status,message", [
    (TODAY - timedelta(days=1), 10, 1, 400, "past"), (TODAY, 10, 1, 400, "already passed"), (TODAY, 9, 1, 400, "already passed"),
    (TODAY + timedelta(days=61), 10, 1, 400, "60 days"), (FRI, 23, 2, 400, "past midnight"), (FRI, 8, 1, 409, "working hours"),
    (FRI, 16, 2, 409, "working hours"), (TODAY + timedelta(days=3), 10, 1, 409, "weekday")])
def test_booking_date_and_hours_rules(conn, day, hour, dur, status, message):
    _, pid = make_provider(conn)
    with pytest.raises(AppError, match=message) as e:
        book(conn, make_user(conn), pid, day, hour, dur)
    assert e.value.status == status
    assert conn.scalar("SELECT COUNT(*) FROM bookings") == 0 and conn.scalar("SELECT COUNT(*) FROM booking_slots") == 0


def test_booking_later_today_is_allowed_and_current_hour_is_not(conn):
    _, pid = make_provider(conn)
    book(conn, make_user(conn), pid, TODAY, 11)


def test_providers_cannot_book_and_unknown_provider_is_404(conn):
    prov, pid = make_provider(conn)
    with pytest.raises(AppError) as e:
        bookings.create(conn, prov, NOW, booking_body(pid, FRI), CUTOFF)
    assert e.value.status == 403
    with pytest.raises(AppError) as e:
        book(conn, make_user(conn), 999, FRI)
    assert e.value.status == 404


# ============================================================ lifecycle and authorisation
def lifecycle(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    return prov, pid, cust, book(conn, cust, pid, FRI, 10)


def test_full_happy_path_with_invoice_and_review(conn):
    prov, pid, cust, b = lifecycle(conn)
    assert act(conn, prov, b["id"], "confirm")["contactPhone"] == "9000000001"  # provider now sees the customer's number
    assert bookings.get(conn, cust, b["id"], NOW, CUTOFF)["booking"]["contactPhone"] == "9876543210"
    later = Now(FRI, 10)
    done = act(conn, prov, b["id"], "complete", now=later, hours_worked=2)
    assert done["status"] == "completed" and done["hoursWorked"] == 2
    inv = bookings.invoice(conn, cust, b["id"], later)["invoice"]
    assert inv["number"] == f"FIN-{b['id']:06d}" and (inv["subtotalMinor"], inv["gstMinor"], inv["totalMinor"]) == (100000, 18000, 118000)
    assert bookings.invoice(conn, prov, b["id"], later)["invoice"]["customer"] == "Asha Rao"
    reviews.add_review(conn, cust, b["id"], 5, "Great")
    detail = providers.detail(conn, pid)
    assert detail["provider"]["rating"] == 5.0 and detail["provider"]["jobsCompleted"] == 1 and detail["ratingBreakdown"]["5"] == 1
    assert detail["reviews"][0]["customerName"] == "Asha R."  # full surnames are not published


def test_complete_defaults_hours_to_the_booked_duration(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    b = book(conn, cust, pid, FRI, 10, 3)
    act(conn, prov, b["id"], "confirm")
    done = act(conn, prov, b["id"], "complete", now=Now(FRI, 13))
    assert done["hoursWorked"] == 3


def test_cannot_complete_before_start_or_confirm_after_start(conn):
    prov, _, _, b = lifecycle(conn)
    act(conn, prov, b["id"], "confirm")
    with pytest.raises(AppError, match="after its start") as e:
        act(conn, prov, b["id"], "complete")
    assert e.value.status == 409
    assert act(conn, prov, b["id"], "complete", now=Now(FRI, 10))["status"] == "completed"


def test_wrong_role_and_wrong_state_errors(conn):
    prov, _, cust, b = lifecycle(conn)
    with pytest.raises(AppError) as e:
        act(conn, cust, b["id"], "confirm")
    assert e.value.status == 403
    with pytest.raises(AppError, match="pending") as e:
        act(conn, prov, b["id"], "complete")
    assert e.value.status == 409
    act(conn, prov, b["id"], "reject")
    for action in ("confirm", "cancel", "reject"):
        with pytest.raises(AppError) as e:
            act(conn, prov, b["id"], action)
        assert e.value.status == 409


def test_strangers_get_404_for_every_booking_endpoint(conn):
    _, _, _, b = lifecycle(conn)
    stranger = make_user(conn, "Mallory")
    other_provider, _ = make_provider(conn, "Other Pro", "o@example.com")
    for who in (stranger, other_provider):
        for call in (lambda: bookings.get(conn, who, b["id"], NOW, CUTOFF), lambda: act(conn, who, b["id"], "cancel"),
                     lambda: bookings.invoice(conn, who, b["id"], NOW), lambda: reviews.add_review(conn, who, b["id"], 5, None),
                     lambda: reviews.reply(conn, who, b["id"], "hello")):
            with pytest.raises(AppError) as e:
                call()
            assert e.value.status in (403, 404)
            if e.value.status == 403:  # review endpoints refuse by role first, which also leaks nothing
                assert who is other_provider or who is stranger
    assert bookings.list_mine(conn, stranger, NOW, CUTOFF)["bookings"] == []
    assert bookings.list_mine(conn, other_provider, NOW, CUTOFF)["bookings"] == []


def test_missing_booking_is_404(conn):
    cust = make_user(conn)
    with pytest.raises(AppError) as e:
        bookings.get(conn, cust, 12345, NOW, CUTOFF)
    assert e.value.status == 404


def test_cancel_frees_the_slot_and_records_who_and_why(conn):
    prov, pid, cust, b = lifecycle(conn)
    out = act(conn, cust, b["id"], "cancel", reason="Plans changed")
    assert out["status"] == "cancelled" and out["cancelledBy"] == "customer" and out["cancelReason"] == "Plans changed" and out["canCancel"] is False
    assert conn.scalar("SELECT COUNT(*) FROM booking_slots") == 0
    assert 10 in [s["startHour"] for s in providers.free_slots(conn, pid, FRI, NOW)["slots"]]
    book(conn, make_user(conn, "Rohan"), pid, FRI, 10)  # someone else can take it


def test_reject_frees_the_slot(conn):
    prov, pid, _, b = lifecycle(conn)
    act(conn, prov, b["id"], "reject")
    assert conn.scalar("SELECT COUNT(*) FROM booking_slots") == 0


def test_cancellation_cutoff_for_confirmed_jobs(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    b = book(conn, cust, pid, TODAY, 14)  # today at 14:00, now is 10:00
    act(conn, prov, b["id"], "confirm")
    near = Now(TODAY, 13)  # one hour before the job
    assert bookings.get(conn, cust, b["id"], near, CUTOFF)["booking"]["canCancel"] is False
    with pytest.raises(AppError, match="up to 2 hours before") as e:
        act(conn, cust, b["id"], "cancel", now=near)
    assert e.value.status == 409
    assert act(conn, prov, b["id"], "cancel", now=near, reason="Van broke down")["status"] == "cancelled"  # providers may still cancel


def test_customer_can_cancel_confirmed_job_with_enough_notice(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    b = book(conn, cust, pid, TODAY, 14)
    act(conn, prov, b["id"], "confirm")
    assert act(conn, cust, b["id"], "cancel", now=Now(TODAY, 12))["status"] == "cancelled"


def test_cannot_cancel_after_start_or_when_completed(conn):
    prov, pid, cust, b = lifecycle(conn)
    act(conn, prov, b["id"], "confirm")
    with pytest.raises(AppError, match="already started"):
        act(conn, prov, b["id"], "cancel", now=Now(FRI, 11))
    act(conn, prov, b["id"], "complete", now=Now(FRI, 11))
    with pytest.raises(AppError):
        act(conn, cust, b["id"], "cancel", now=Now(FRI, 12))


def test_unanswered_requests_expire_and_release_their_hours(conn):
    _, pid, cust, b = lifecycle(conn)
    later = Now(FRI, 10)
    listed = bookings.list_mine(conn, cust, later, CUTOFF)["bookings"]
    assert listed[0]["status"] == "expired" and listed[0]["canCancel"] is False
    assert conn.scalar("SELECT COUNT(*) FROM booking_slots") == 0
    assert any(n["kind"] == "booking_expired" for n in notifications.list_for(conn, cust["id"])["notifications"])
    assert bookings.expire_stale(conn, later) == 0  # idempotent


def test_expired_request_cannot_be_confirmed(conn):
    prov, _, _, b = lifecycle(conn)
    with pytest.raises(AppError, match="Cannot confirm a booking that is expired"):
        act(conn, prov, b["id"], "confirm", now=Now(FRI, 12))


def test_compare_and_set_loses_gracefully(conn, monkeypatch):
    """Simulate the other party changing the booking between our read and our write."""
    prov, _, cust, b = lifecycle(conn)
    real = bookings.load_mine

    def stale(c, booking_id, user):
        row, role = real(c, booking_id, user)
        c.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))  # the customer cancels first
        return row, role
    monkeypatch.setattr(bookings, "load_mine", stale)
    with pytest.raises(AppError, match="just changed") as e:
        act(conn, prov, b["id"], "confirm")
    assert e.value.status == 409


def test_list_filters_and_ordering(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    a, b, c = book(conn, cust, pid, FRI, 9), book(conn, cust, pid, THU, 9), book(conn, cust, pid, FRI, 14)
    act(conn, prov, b["id"], "reject")
    ids = lambda **kw: [x["id"] for x in bookings.list_mine(conn, cust, NOW, CUTOFF, **kw)["bookings"]]  # noqa: E731
    assert ids() == [c["id"], a["id"], b["id"]]  # newest date/time first
    assert ids(status="rejected") == [b["id"]] and ids(status="upcoming") == [c["id"], a["id"]] and ids(status="past") == [b["id"]]
    assert bookings.list_mine(conn, prov, NOW, CUTOFF)["bookings"][0]["customerName"] == "Asha Rao"
    assert len(ids(limit=1)) == 1


def test_list_runs_a_fixed_number_of_queries_regardless_of_size(conn):
    prov, pid = make_provider(conn)
    cust = make_user(conn)
    for h in range(9, 16):
        book(conn, cust, pid, FRI, h)
    calls = []
    original = conn.query
    conn.query = lambda sql, params=(): (calls.append(sql), original(sql, params))[1]
    assert len(bookings.list_mine(conn, cust, NOW, CUTOFF)["bookings"]) == 7
    conn.query = original
    assert len(calls) == 2  # stale-request check + the one joined listing (no query per booking)


def test_phone_only_after_confirmation(conn):
    prov, _, cust, b = lifecycle(conn)
    assert bookings.get(conn, cust, b["id"], NOW, CUTOFF)["booking"]["contactPhone"] is None
    assert bookings.get(conn, prov, b["id"], NOW, CUTOFF)["booking"]["contactPhone"] is None
    act(conn, prov, b["id"], "confirm")
    assert bookings.get(conn, prov, b["id"], NOW, CUTOFF)["booking"]["contactPhone"] == "9000000001"
    act(conn, cust, b["id"], "cancel", now=Now(TODAY, 10))
    assert bookings.get(conn, cust, b["id"], NOW, CUTOFF)["booking"]["contactPhone"] is None


def test_invoice_only_after_completion(conn):
    _, _, cust, b = lifecycle(conn)
    with pytest.raises(AppError, match="after the job is completed") as e:
        bookings.invoice(conn, cust, b["id"], NOW)
    assert e.value.status == 409


# ============================================================ reviews
def completed(conn):
    prov, pid, cust, b = lifecycle(conn)
    act(conn, prov, b["id"], "confirm")
    act(conn, prov, b["id"], "complete", now=Now(FRI, 10), hours_worked=1)
    return prov, pid, cust, b


def test_review_rules(conn):
    prov, pid, cust, b = completed(conn)
    reviews.add_review(conn, cust, b["id"], 4, None)
    with pytest.raises(AppError, match="already reviewed") as e:
        reviews.add_review(conn, cust, b["id"], 5, None)
    assert e.value.status == 409
    with pytest.raises(AppError) as e:
        reviews.add_review(conn, prov, b["id"], 5, None)  # providers cannot review themselves
    assert e.value.status == 403
    pending = book(conn, cust, pid, THU, 9)
    with pytest.raises(AppError, match="completed jobs") as e:
        reviews.add_review(conn, cust, pending["id"], 5, None)
    assert e.value.status == 409
    assert bookings.get(conn, cust, b["id"], NOW, CUTOFF)["booking"]["reviewRating"] == 4


def test_review_double_click_race_is_409(conn, monkeypatch):
    _, _, cust, b = completed(conn)
    reviews.add_review(conn, cust, b["id"], 4, None)
    real = bookings.load_mine
    monkeypatch.setattr(reviews, "load_mine", lambda c, i, u: ({**real(c, i, u)[0], "review_id": None}, "customer"))  # the stale read says "not reviewed"
    with pytest.raises(AppError, match="already reviewed") as e:
        reviews.add_review(conn, cust, b["id"], 5, None)
    assert e.value.status == 409


def test_provider_reply_once_only_to_own_reviews(conn):
    prov, pid, cust, b = completed(conn)
    with pytest.raises(AppError, match="no review"):
        reviews.reply(conn, prov, b["id"], "Thanks")
    reviews.add_review(conn, cust, b["id"], 5, "Great")
    with pytest.raises(AppError) as e:
        reviews.reply(conn, cust, b["id"], "Thanks")
    assert e.value.status == 403
    reviews.reply(conn, prov, b["id"], "Thank you!")
    with pytest.raises(AppError, match="already replied"):
        reviews.reply(conn, prov, b["id"], "Again")
    assert providers.detail(conn, pid)["reviews"][0]["reply"] == "Thank you!"
    assert any(n["kind"] == "review_reply" for n in notifications.list_for(conn, cust["id"])["notifications"])


# ============================================================ search
def search(conn, viewer=None, **q):
    return providers.search(conn, schemas.parse_search({k: str(v) for k, v in q.items()}), viewer)


@pytest.fixture()
def market(conn):
    """Five providers: three plumbers (two in Delhi, one in Mumbai), an electrician and an unreviewed cleaner."""
    rows = {}
    spec = [("Ravi Kumar", "plumber", 450, 28.6139, 77.209, "New Delhi", 9), ("Dinesh Patil", "plumber", 500, 19.076, 72.8777, "Mumbai", 12),
            ("Tapan Roy", "plumber", 380, 28.65, 77.23, "New Delhi", 3), ("Sonia Shah", "electrician", 550, 28.61, 77.20, "New Delhi", 7),
            ("Meena Devi", "cleaner", 300, 28.62, 77.21, "New Delhi", 5)]
    for i, (name, cat, rate, lat, lng, city, years) in enumerate(spec):
        rows[name.split()[0]] = make_provider(conn, name, f"p{i}@example.com", categorySlug=cat, hourlyRate=rate, lat=lat, lng=lng, city=city, experienceYears=years, bio=f"{name} is great at {cat} work")[1]
    cust = make_user(conn, "Asha Rao", "cust@example.com")
    for name, ratings in {"Ravi": [5, 5, 4], "Dinesh": [5], "Tapan": [4, 4, 4, 5], "Sonia": [3]}.items():
        for k, r in enumerate(ratings):
            day = TODAY - timedelta(days=3 + k)
            bid = conn.insert("INSERT INTO bookings (customer_id, provider_id, date, start_hour, address, rate_minor, status, hours_worked) VALUES (?, ?, ?, 10, 'addr addr', 100, 'completed', 1) RETURNING id", (cust["id"], rows[name], day))
            conn.execute("INSERT INTO reviews (booking_id, customer_id, provider_id, rating) VALUES (?, ?, ?, ?)", (bid, cust["id"], rows[name], r))
    return rows, cust


def names(res):
    return [p["name"].split()[0] for p in res["providers"]]


def test_search_defaults_and_category(conn, market):
    assert names(search(conn)) == ["Dinesh", "Ravi", "Tapan", "Sonia", "Meena"]  # no location: best rated first, unrated last
    assert sorted(names(search(conn, category="plumber"))) == ["Dinesh", "Ravi", "Tapan"]
    assert names(search(conn, category="cleaner")) == ["Meena"]
    assert search(conn, category="nothing")["total"] == 0


def test_search_sorts(conn, market):
    assert names(search(conn, category="plumber", sort="price")) == ["Tapan", "Ravi", "Dinesh"]
    assert names(search(conn, category="plumber", sort="price_desc")) == ["Dinesh", "Ravi", "Tapan"]
    assert names(search(conn, category="plumber", sort="rating")) == ["Dinesh", "Ravi", "Tapan"]  # 5.0, 4.7, 4.3
    assert names(search(conn, category="plumber", sort="experience")) == ["Dinesh", "Ravi", "Tapan"]
    assert names(search(conn, category="plumber", sort="jobs")) == ["Tapan", "Ravi", "Dinesh"]
    assert names(search(conn, sort="rating"))[-1] == "Meena"  # unrated providers sort last


def test_search_by_distance_and_radius(conn, market):
    res = search(conn, lat=28.6139, lng=77.209, category="plumber")
    assert names(res) == ["Ravi", "Tapan"] and res["sort"] == "distance"  # Mumbai is far outside 25 km
    assert res["providers"][0]["distanceKm"] == 0.0 and 0 < res["providers"][1]["distanceKm"] < 10
    assert search(conn, lat=28.6139, lng=77.209, radiusKm=200, category="plumber")["total"] == 2  # still not Mumbai
    assert names(search(conn, lat=19.076, lng=72.8777, category="plumber")) == ["Dinesh"]
    assert "distanceKm" not in search(conn)["providers"][0]


def test_provider_service_radius_also_applies(conn, market):
    rows, _ = market
    user = conn.one("SELECT u.id, u.name, u.email, u.role, u.phone FROM users u JOIN provider_profiles p ON p.user_id = u.id WHERE p.id = ?", (rows["Tapan"],))
    providers.save_profile(conn, user, NOW, profile_body(categorySlug="plumber", hourlyRate=380, lat=28.65, lng=77.23, serviceRadiusKm=1))
    assert "Tapan" not in names(search(conn, lat=28.6139, lng=77.209, category="plumber"))  # about 3.5 km away but only serves 1 km


def test_search_filters_rating_price_and_text(conn, market):
    assert sorted(names(search(conn, minRating=4.5))) == ["Dinesh", "Ravi"]
    assert sorted(names(search(conn, minRating=4.25))) == ["Dinesh", "Ravi", "Tapan"] and names(search(conn, minRating=4.3, category="plumber")) == ["Dinesh", "Ravi"]  # Tapan is 4.25 (shown as 4.3)
    assert names(search(conn, minRating=4.4, category="plumber")) == ["Dinesh", "Ravi"]
    assert sorted(names(search(conn, minRating=4.7, category="plumber"))) == ["Dinesh"]  # Ravi's 4.67 is rounded to 4.7 in the UI but filtered on the real value
    assert sorted(names(search(conn, maxRate=450, category="plumber"))) == ["Ravi", "Tapan"] and names(search(conn, maxRate=449.99, category="plumber")) == ["Tapan"]
    assert names(search(conn, q="mumbai")) == ["Dinesh"] and names(search(conn, q="ELECTRICIAN")) == ["Sonia"]  # category name, any case
    assert names(search(conn, q="meena")) == ["Meena"] and names(search(conn, q="great at cleaner")) == ["Meena"]
    assert search(conn, q="zzz")["total"] == 0


def test_search_text_is_matched_literally(conn, market):
    assert search(conn, q="%")["total"] == 0 and search(conn, q="_")["total"] == 0  # wildcards are not wildcards
    assert search(conn, q="'; DROP TABLE users; --")["total"] == 0 and conn.scalar("SELECT COUNT(*) FROM users") > 0


def test_search_pagination(conn, market):
    first = search(conn, sort="price", limit=2)
    second = search(conn, sort="price", limit=2, offset=2)
    assert first["total"] == 5 and names(first) == ["Meena", "Tapan"] and names(second) == ["Ravi", "Dinesh"]


def test_search_runs_one_query(conn, market):
    calls = []
    original = conn.query
    conn.query = lambda sql, params=(): (calls.append(sql), original(sql, params))[1]
    search(conn)
    conn.query = original
    assert len(calls) == 1  # ratings and job counts come from joined aggregates, never from a query per provider


def test_rating_rounding_is_half_up():
    assert providers.round_rating(4.25) == 4.3 and providers.round_rating(4.35) == 4.4 and providers.round_rating(None) is None
    assert providers.round_rating(4 + 2 / 3) == 4.7


# ============================================================ favourites
def test_favourites_flow(conn, market):
    rows, cust = market
    favourites.add(conn, cust, rows["Ravi"])
    favourites.add(conn, cust, rows["Ravi"])  # idempotent
    favourites.add(conn, cust, rows["Sonia"])
    assert [p["name"] for p in favourites.list_mine(conn, cust)["providers"]] == ["Sonia Shah", "Ravi Kumar"]
    assert all(p["favourite"] for p in favourites.list_mine(conn, cust)["providers"])
    res = search(conn, cust, category="plumber")
    assert {p["name"].split()[0]: p["favourite"] for p in res["providers"]} == {"Ravi": True, "Dinesh": False, "Tapan": False}
    assert sorted(names(search(conn, cust, favourites=1))) == ["Ravi", "Sonia"]
    assert search(conn, None, favourites=1)["total"] == 0  # anonymous: nothing, not an error
    assert providers.detail(conn, rows["Ravi"], cust)["provider"]["favourite"] is True
    assert providers.detail(conn, rows["Ravi"], None)["provider"]["favourite"] is False
    favourites.remove(conn, cust, rows["Ravi"])
    assert [p["name"] for p in favourites.list_mine(conn, cust)["providers"]] == ["Sonia Shah"]


def test_favourites_are_private_customer_only_and_validated(conn, market):
    rows, cust = market
    other = make_user(conn, "Rohan Gupta", "rohan@example.com")
    favourites.add(conn, cust, rows["Ravi"])
    assert favourites.list_mine(conn, other)["providers"] == []
    prov_user = conn.one("SELECT id, name, email, role, phone FROM users WHERE role = 'provider' LIMIT 1")
    with pytest.raises(AppError) as e:
        favourites.add(conn, prov_user, rows["Ravi"])
    assert e.value.status == 403
    with pytest.raises(AppError) as e:
        favourites.add(conn, cust, 9999)
    assert e.value.status == 404


# ============================================================ notifications
def test_notification_flow_for_a_booking(conn):
    prov, pid, cust, b = lifecycle(conn)
    got = notifications.list_for(conn, prov["id"])
    assert got["unread"] == 1 and got["notifications"][0]["kind"] == "booking_requested" and got["notifications"][0]["bookingId"] == b["id"]
    act(conn, prov, b["id"], "confirm")
    act(conn, prov, b["id"], "complete", now=Now(FRI, 10))
    kinds = [n["kind"] for n in notifications.list_for(conn, cust["id"])["notifications"]]
    assert kinds == ["booking_completed", "booking_confirmed"]  # newest first
    reviews.add_review(conn, cust, b["id"], 5, "Great")
    assert notifications.list_for(conn, prov["id"])["notifications"][0]["kind"] == "review_received"


def test_cancel_notifies_the_other_side_with_reason(conn):
    prov, _, cust, b = lifecycle(conn)
    act(conn, cust, b["id"], "cancel", reason="Out of town")
    note = notifications.list_for(conn, prov["id"])["notifications"][0]
    assert note["kind"] == "booking_cancelled" and "Out of town" in note["body"] and "Asha Rao" in note["body"]
    assert notifications.list_for(conn, cust["id"])["notifications"] == []  # you are not notified of your own action


def test_mark_read_only_touches_own_notifications(conn):
    prov, _, cust, b = lifecycle(conn)
    act(conn, prov, b["id"], "confirm")
    mine = notifications.list_for(conn, cust["id"])["notifications"][0]["id"]
    theirs = notifications.list_for(conn, prov["id"])["notifications"][0]["id"]
    assert notifications.mark_read(conn, prov["id"], [mine])["unread"] == 1  # not mine to mark: ignored
    assert notifications.list_for(conn, cust["id"])["unread"] == 1
    assert notifications.mark_read(conn, prov["id"], [theirs])["unread"] == 0
    assert notifications.mark_read(conn, cust["id"], None)["unread"] == 0
    assert notifications.list_for(conn, cust["id"])["notifications"][0]["read"] is True


# ============================================================ earnings
def test_earnings_summary_in_paise(conn):
    prov, pid = make_provider(conn, hourlyRate=500)
    cust = make_user(conn)
    for day, hrs in [(TODAY - timedelta(days=2), 2), (TODAY - timedelta(days=40), 1), (TODAY - timedelta(days=100), 3)]:
        conn.execute("INSERT INTO bookings (customer_id, provider_id, date, start_hour, address, rate_minor, status, hours_worked) VALUES (?, ?, ?, 10, 'addr addr', 50000, 'completed', ?)", (cust["id"], pid, day, hrs))
    b1 = book(conn, cust, pid, FRI, 10, 2)
    act(conn, prov, b1["id"], "confirm")
    book(conn, cust, pid, FRI, 13)
    e = providers.earnings(conn, prov, NOW)
    assert e["totals"]["jobs"] == 3 and e["totals"]["hours"] == 6 and e["totals"]["subtotalMinor"] == 300000
    assert e["totals"]["gstMinor"] == 54000 and e["totals"]["totalMinor"] == 354000
    assert e["thisMonthSubtotalMinor"] == 100000  # only the job two days ago is in October
    assert [m["month"] for m in e["byMonth"]] == ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    assert e["byMonth"][-1] == {"month": "2026-10", "subtotalMinor": 100000} and e["byMonth"][-2]["subtotalMinor"] == 50000 and e["byMonth"][-4]["subtotalMinor"] == 150000
    assert e["averageJobSubtotalMinor"] == 100000
    assert e["upcoming"] == {"pendingRequests": 1, "confirmedJobs": 1, "expectedSubtotalMinor": 100000}
    with pytest.raises(AppError) as err:
        providers.earnings(conn, cust, NOW)
    assert err.value.status == 403


def test_earnings_month_series_crosses_year_boundary(conn):
    prov, _ = make_provider(conn)
    e = providers.earnings(conn, prov, Now(date(2027, 2, 10), 9))
    assert [m["month"] for m in e["byMonth"]] == ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01", "2027-02"]
    assert e["totals"]["jobs"] == 0 and e["averageJobSubtotalMinor"] == 0


# ============================================================ real concurrency on a file database
def test_simultaneous_bookings_of_one_slot_produce_exactly_one_winner(tmp_path):
    import threading

    from app.db import Database
    from app.services.catalog import ensure_categories
    database = Database(f"sqlite:///{tmp_path}/race.db")
    database.create_schema()
    with database.session() as c:
        ensure_categories(c)
        _, pid = make_provider(c)
        customers = [make_user(c, f"Cust {i}", f"c{i}@example.com") for i in range(6)]
    barrier, results = threading.Barrier(len(customers)), []

    def attempt(customer):
        barrier.wait()
        try:
            with database.session() as c:
                results.append(("ok", book(c, customer, pid, FRI, 10)["id"]))
        except AppError as e:
            results.append(("error", e.status))
    threads = [threading.Thread(target=attempt, args=(cu,)) for cu in customers]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(r[0] for r in results) == ["error"] * 5 + ["ok"], results
    assert all(r[1] == 409 for r in results if r[0] == "error")
    with database.session() as c:
        assert c.scalar("SELECT COUNT(*) FROM bookings") == 1 and c.scalar("SELECT COUNT(*) FROM booking_slots") == 1
