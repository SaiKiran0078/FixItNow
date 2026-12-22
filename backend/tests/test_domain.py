"""Pure business rules: no database, no framework."""
from datetime import date, datetime, timezone

import pytest

from app.domain import flow, geo, pricing, slots
from app.domain.clock import MAX_ADVANCE_DAYS, Now, has_started, horizon, now_in
from app.errors import AppError

WED = date(2026, 10, 14)
MON_WINDOW = [{"weekday": 3, "start_hour": 9, "end_hour": 13}]  # Wednesday 09-13


def test_now_in_uses_business_timezone_not_utc():
    at = datetime(2026, 10, 14, 20, 0, tzinfo=timezone.utc)  # 01:30 next day in India
    assert now_in("Asia/Kolkata", at) == Now(date(2026, 10, 15), 1)
    assert now_in("UTC", at) == Now(date(2026, 10, 14), 20)
    assert now_in("America/Los_Angeles", at) == Now(date(2026, 10, 14), 13)


def test_hours_until_and_has_started():
    now = Now(WED, 10)
    assert now.hours_until(WED, 12) == 2 and now.hours_until(date(2026, 10, 15), 9) == 23 and now.hours_until(WED, 10) == 0
    assert has_started(WED, 10, now) and not has_started(WED, 11, now) and has_started(date(2026, 10, 13), 23, now)
    assert horizon(now) == date(2026, 12, 13) and MAX_ADVANCE_DAYS == 60


@pytest.mark.parametrize("day,wd", [(date(2026, 10, 11), 0), (date(2026, 10, 12), 1), (date(2026, 10, 17), 6), (date(2024, 2, 29), 4)])
def test_weekday_uses_sunday_zero(day, wd):
    assert slots.weekday_of(day) == wd


def test_free_starts_basic_and_taken():
    assert slots.free_starts(WED, MON_WINDOW, set()) == [9, 10, 11, 12]
    assert slots.free_starts(WED, MON_WINDOW, {10, 12}) == [9, 11]
    assert slots.free_starts(date(2026, 10, 15), MON_WINDOW, set()) == []  # Thursday: not a working day


def test_free_starts_hides_started_hours_today_only():
    assert slots.free_starts(WED, MON_WINDOW, set(), Now(WED, 10)) == [11, 12]
    assert slots.free_starts(WED, MON_WINDOW, set(), Now(WED, 13)) == []
    assert slots.free_starts(WED, MON_WINDOW, set(), Now(date(2026, 10, 13), 23)) == [9, 10, 11, 12]


def test_free_starts_respects_duration_and_gaps():
    assert slots.free_starts(WED, MON_WINDOW, set(), duration=3) == [9, 10]  # must fit before 13:00
    assert slots.free_starts(WED, MON_WINDOW, {11}, duration=2) == [9]  # 9-11 fits, 10-12 and 11-13 hit the booking, 12-14 overflows
    assert slots.free_starts(WED, MON_WINDOW, set(), duration=5) == []


def test_day_off_closes_everything():
    assert slots.free_starts(WED, MON_WINDOW, set(), day_off=True) == []


def test_why_unavailable_messages():
    assert "not working on that day" in slots.why_unavailable(WED, 9, MON_WINDOW, set(), 1, True)
    assert "weekday" in slots.why_unavailable(date(2026, 10, 15), 9, MON_WINDOW, set(), 1, False)
    assert "working hours" in slots.why_unavailable(WED, 14, MON_WINDOW, set(), 1, False)
    assert "working hours" in slots.why_unavailable(WED, 12, MON_WINDOW, set(), 2, False)
    assert "no longer available" in slots.why_unavailable(WED, 10, MON_WINDOW, {10}, 1, False)


def test_outside_windows_finds_stranded_bookings():
    ok = {"date": WED, "start_hour": 10, "duration_hours": 2}
    late = {"date": WED, "start_hour": 12, "duration_hours": 2}
    wrong_day = {"date": date(2026, 10, 15), "start_hour": 10, "duration_hours": 1}
    assert slots.outside_windows([ok, late, wrong_day], MON_WINDOW) == [late, wrong_day]


def test_labels():
    assert slots.hour_label(9) == "09:00" and slots.range_label(9) == "09:00 - 10:00" and slots.range_label(9, 3) == "09:00 - 12:00"


# ---- state machine
@pytest.mark.parametrize("current,action,role,expected", [
    ("pending", "confirm", "provider", "confirmed"), ("pending", "reject", "provider", "rejected"), ("confirmed", "complete", "provider", "completed"),
    ("pending", "cancel", "customer", "cancelled"), ("confirmed", "cancel", "provider", "cancelled")])
def test_allowed_transitions(current, action, role, expected):
    assert flow.next_status(current, action, role) == expected


@pytest.mark.parametrize("current,action,role,status", [
    ("pending", "confirm", "customer", 403), ("pending", "complete", "provider", 409), ("confirmed", "confirm", "provider", 409),
    ("completed", "cancel", "customer", 409), ("cancelled", "confirm", "provider", 409), ("rejected", "cancel", "provider", 409),
    ("expired", "confirm", "provider", 409), ("pending", "explode", "provider", 400), ("confirmed", "reject", "provider", 409)])
def test_forbidden_transitions(current, action, role, status):
    with pytest.raises(AppError) as e:
        flow.next_status(current, action, role)
    assert e.value.status == status


def test_timing_rules():
    now = Now(WED, 10)
    tomorrow = date(2026, 10, 15)
    with pytest.raises(AppError, match="expired"):
        flow.check_timing("confirm", "provider", "pending", WED, 10, now, 2)
    flow.check_timing("confirm", "provider", "pending", WED, 11, now, 2)
    with pytest.raises(AppError, match="after its start"):
        flow.check_timing("complete", "provider", "confirmed", WED, 11, now, 2)
    flow.check_timing("complete", "provider", "confirmed", WED, 10, now, 2)
    with pytest.raises(AppError, match="already started"):
        flow.check_timing("cancel", "customer", "pending", WED, 9, now, 2)
    # a customer may cancel a confirmed job until the cut-off, a provider any time before the start
    with pytest.raises(AppError, match="2 hours"):
        flow.check_timing("cancel", "customer", "confirmed", WED, 11, now, 2)
    flow.check_timing("cancel", "customer", "confirmed", WED, 12, now, 2)
    flow.check_timing("cancel", "customer", "pending", WED, 11, now, 2)  # pending is always free to withdraw
    flow.check_timing("cancel", "provider", "confirmed", WED, 11, now, 2)
    flow.check_timing("cancel", "customer", "confirmed", tomorrow, 9, now, 2)
    assert flow.can_cancel("customer", "confirmed", WED, 11, now, 2) is False
    assert flow.can_cancel("customer", "confirmed", tomorrow, 9, now, 2) is True
    assert flow.can_cancel("customer", "completed", tomorrow, 9, now, 2) is False


# ---- money
def test_invoice_math_in_integer_paise():
    inv = pricing.compute_invoice(49900, 2)
    assert (inv["subtotalMinor"], inv["gstMinor"], inv["totalMinor"]) == (99800, 17964, 117764)
    assert pricing.compute_invoice(45000, 1)["gstMinor"] == 8100


def test_gst_rounds_half_up_not_bankers():
    assert pricing.gst_of(25) == 5  # 4.5 -> 5 (banker's rounding would give 4)
    assert pricing.gst_of(75) == 14  # 13.5 -> 14
    assert pricing.gst_of(250) == 45 and pricing.gst_of(3) == 1 and pricing.gst_of(0) == 0


def test_totals_never_float():
    for rate in (1, 99, 19999, 123457):
        for hours in range(1, 13):
            inv = pricing.compute_invoice(rate, hours)
            assert all(isinstance(inv[k], int) for k in ("subtotalMinor", "gstMinor", "totalMinor"))
            assert inv["totalMinor"] == inv["subtotalMinor"] + inv["gstMinor"]


@pytest.mark.parametrize("rupees,minor", [(499, 49900), (19.99, 1999), ("0.1", 10), (1234.565, 123457), (50, 5000), (0.29, 29)])
def test_to_minor_exact(rupees, minor):
    assert pricing.to_minor(rupees) == minor


# ---- geo
def test_haversine_known_distances():
    assert geo.haversine_km(28.6139, 77.209, 28.6139, 77.209) == 0
    assert 1130 < geo.haversine_km(28.6139, 77.209, 19.076, 72.8777) < 1175  # Delhi - Mumbai is about 1150 km


def test_bounding_box_contains_everything_in_radius():
    lo_lat, hi_lat, lo_lng, hi_lng = geo.bounding_box(28.6, 77.2, 25)
    for dlat, dlng in [(0.2, 0), (0, 0.25), (-0.2, 0), (0, -0.25), (0.15, 0.15)]:
        lat, lng = 28.6 + dlat, 77.2 + dlng
        if geo.haversine_km(28.6, 77.2, lat, lng) <= 25:
            assert lo_lat <= lat <= hi_lat and lo_lng <= lng <= hi_lng
    assert geo.bounding_box(89.9, 10, 25) == (-90.0, 90.0, -180.0, 180.0)
    assert geo.bounding_box(0, 179.9, 50)[2:] == (-180.0, 180.0)
