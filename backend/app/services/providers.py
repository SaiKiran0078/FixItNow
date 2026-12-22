"""Provider search, public pages, a provider's own profile, free slots, days off and earnings."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..db import Conn, as_date
from ..domain import geo, pricing, slots as slotlib
from ..domain.clock import MAX_ADVANCE_DAYS, Now, horizon
from ..domain.flow import LIVE
from ..errors import bad_request, conflict, forbidden, not_found
from .common import day_iso, first_name_initial, iso, like_pattern, is_unique_violation

SELECT = """
SELECT p.id, p.user_id, p.headline, p.bio, p.hourly_rate_minor, p.city, p.lat, p.lng, p.service_radius_km, p.experience_years, p.is_active,
       u.name AS provider_name, c.slug AS category_slug, c.name AS category_name, c.icon AS category_icon,
       COALESCE(rv.cnt, 0) AS review_count, rv.avg_rating, COALESCE(jb.done, 0) AS jobs_done,
       CASE WHEN f.user_id IS NULL THEN 0 ELSE 1 END AS is_favourite,
       COALESCE(v.status, 'not_submitted') AS verification_status
FROM provider_profiles p
JOIN users u ON u.id = p.user_id
JOIN categories c ON c.id = p.category_id
LEFT JOIN (SELECT provider_id, AVG(rating) AS avg_rating, COUNT(*) AS cnt FROM reviews GROUP BY provider_id) rv ON rv.provider_id = p.id
LEFT JOIN (SELECT provider_id, COUNT(*) AS done FROM bookings WHERE status = 'completed' GROUP BY provider_id) jb ON jb.provider_id = p.id
LEFT JOIN favourites f ON f.provider_id = p.id AND f.user_id = ?
LEFT JOIN provider_verifications v ON v.provider_id = p.id
"""


def round_rating(avg) -> float | None:
    if avg is None:
        return None
    return float(Decimal(str(float(avg))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def present(r: dict, distance_km: float | None = None) -> dict:
    out = {
        "id": r["id"], "name": r["provider_name"],
        "category": {"slug": r["category_slug"], "name": r["category_name"], "icon": r["category_icon"]},
        "headline": r["headline"], "bio": r["bio"], "hourlyRateMinor": r["hourly_rate_minor"],
        "city": r["city"], "lat": r["lat"], "lng": r["lng"], "serviceRadiusKm": r["service_radius_km"],
        "experienceYears": r["experience_years"], "jobsCompleted": int(r["jobs_done"]), "isActive": bool(r["is_active"]),
        "rating": round_rating(r["avg_rating"]), "reviewCount": int(r["review_count"]), "favourite": bool(r["is_favourite"]),
        "verificationStatus": r.get("verification_status") or "not_submitted", "verified": r.get("verification_status") == "verified",
    }
    if distance_km is not None:
        out["distanceKm"] = round(distance_km, 1)
    return out


def _windows(conn: Conn, provider_id: int) -> list[dict]:
    return conn.query("SELECT weekday, start_hour, end_hour FROM availability WHERE provider_id = ? ORDER BY weekday", (provider_id,))


def _present_windows(rows: list[dict]) -> list[dict]:
    return [{"weekday": a["weekday"], "startHour": a["start_hour"], "endHour": a["end_hour"]} for a in rows]


# ------------------------------------------------------------------ search

def search(conn: Conn, params: dict, viewer: dict | None = None) -> dict:
    where, args = ["p.is_active = ?", "NOT EXISTS (SELECT 1 FROM admin_account_controls ac WHERE ac.user_id=p.user_id AND ac.status='suspended')"], [True]
    if params["category"]:
        where.append("c.slug = ?"); args.append(params["category"])
    if params.get("city"):
        where.append("LOWER(p.city) LIKE ? ESCAPE '!'"); args.append(like_pattern(params["city"]))
    if params["max_rate"] is not None:
        where.append("p.hourly_rate_minor <= ?"); args.append(pricing.to_minor(params["max_rate"]))
    if params["min_rating"]:
        where.append("COALESCE(rv.avg_rating, 0) >= ?"); args.append(params["min_rating"])  # compared unrounded
    if params["q"]:
        pat = like_pattern(params["q"])
        where.append("(" + " OR ".join(f"LOWER(COALESCE({col}, '')) LIKE ? ESCAPE '!'" for col in ("u.name", "p.headline", "p.bio", "p.city", "c.name")) + ")")
        args += [pat] * 5
    if params["favourites_only"]:
        if viewer is None:
            return {"providers": [], "total": 0}
        where.append("f.user_id IS NOT NULL")
    origin = None
    if params["lat"] is not None:
        origin = (params["lat"], params["lng"])
        lo_lat, hi_lat, lo_lng, hi_lng = geo.bounding_box(*origin, params["radius_km"])
        where.append("p.lat BETWEEN ? AND ? AND p.lng BETWEEN ? AND ?"); args += [lo_lat, hi_lat, lo_lng, hi_lng]
    rows = conn.query(SELECT + " WHERE " + " AND ".join(where), (viewer["id"] if viewer else None, *args))

    results = []
    for r in rows:
        d = geo.haversine_km(*origin, r["lat"], r["lng"]) if origin else None
        # must be inside what the customer asked for AND inside the provider's own service area
        if d is not None and d > min(params["radius_km"], r["service_radius_km"]):
            continue
        results.append(present(r, d))

    sort = params["sort"] or ("distance" if origin else "rating")
    if sort == "distance" and not origin:
        sort = "rating"
    keys = {
        "distance": lambda p: (p["distanceKm"], p["id"]),
        "rating": lambda p: (-(p["rating"] or 0), -p["reviewCount"], p["hourlyRateMinor"], p["id"]),
        "price": lambda p: (p["hourlyRateMinor"], -(p["rating"] or 0), p["id"]),
        "price_desc": lambda p: (-p["hourlyRateMinor"], p["id"]),
        "experience": lambda p: (-p["experienceYears"], p["id"]),
        "jobs": lambda p: (-p["jobsCompleted"], p["id"]),
    }
    results.sort(key=keys[sort])
    total = len(results)
    # Separate provider matches from mappable profiles so the UI never implies
    # that every result has a public map pin.
    mapped_total = sum(1 for provider in results if provider["lat"] is not None and provider["lng"] is not None)
    return {
        "providers": results[params["offset"]: params["offset"] + params["limit"]],
        "total": total,
        "mappedTotal": mapped_total,
        "sort": sort,
    }


# ------------------------------------------------------------------ public page

def detail(conn: Conn, provider_id: int, viewer: dict | None = None) -> dict:
    row = conn.one(SELECT + " WHERE p.id = ?", (viewer["id"] if viewer else None, provider_id))
    if not row or not row["is_active"]:
        raise not_found("Provider")
    reviews = conn.query(
        "SELECT r.id, r.rating, r.comment, r.reply, r.replied_at, r.created_at, u.name AS customer_name FROM reviews r JOIN users u ON u.id = r.customer_id "
        "WHERE r.provider_id = ? ORDER BY r.id DESC LIMIT 20", (provider_id,))
    dist = conn.query("SELECT rating, COUNT(*) AS n FROM reviews WHERE provider_id = ? GROUP BY rating", (provider_id,))
    breakdown = {str(i): 0 for i in range(1, 6)}
    for d in dist:
        breakdown[str(d["rating"])] = int(d["n"])
    return {
        "provider": present(row),
        "availability": _present_windows(_windows(conn, provider_id)),
        "ratingBreakdown": breakdown,
        "reviews": [{"id": r["id"], "rating": r["rating"], "comment": r["comment"], "customerName": first_name_initial(r["customer_name"]),
                     "reply": r["reply"], "repliedAt": iso(r["replied_at"]), "createdAt": iso(r["created_at"])} for r in reviews],
    }


# ------------------------------------------------------------------ own profile

def own_profile(conn: Conn, user_id: int) -> dict | None:
    row = conn.one(SELECT + " WHERE p.user_id = ?", (None, user_id))
    if not row:
        return None
    return {**present(row), "availability": _present_windows(_windows(conn, row["id"]))}


def profile_row(conn: Conn, user: dict) -> dict:
    if user["role"] != "provider":
        raise forbidden("Only providers can do this")
    row = conn.one("SELECT id FROM provider_profiles WHERE user_id = ?", (user["id"],))
    if not row:
        raise not_found("Provider profile")
    return row


def save_profile(conn: Conn, user: dict, now: Now, body) -> dict:
    category = conn.one("SELECT id FROM categories WHERE slug = ?", (body.categorySlug,))
    if not category:
        raise bad_request("Unknown category")
    data = (category["id"], body.headline, body.bio, pricing.to_minor(body.hourlyRate), body.city, body.lat, body.lng,
            body.serviceRadiusKm, body.experienceYears, body.isActive)
    existing = conn.one("SELECT id FROM provider_profiles WHERE user_id = ?", (user["id"],))
    if existing:
        # Changing working hours must not strand a customer who has already booked.
        upcoming = conn.query(
            "SELECT id, date, start_hour, duration_hours FROM bookings WHERE provider_id = ? AND date >= ? AND status IN ('pending', 'confirmed')", (existing["id"], now.date))
        stranded = slotlib.outside_windows([{**b, "date": as_date(b["date"])} for b in upcoming], body.availability)
        if stranded:
            first = stranded[0]
            raise conflict(f"You have {len(stranded)} upcoming booking(s) outside these working hours (for example on {day_iso(first['date'])} at {slotlib.hour_label(first['start_hour'])}). Cancel or complete them first, or keep those hours open")
        conn.execute("UPDATE provider_profiles SET category_id=?, headline=?, bio=?, hourly_rate_minor=?, city=?, lat=?, lng=?, service_radius_km=?, experience_years=?, is_active=? WHERE id=?", (*data, existing["id"]))
        pid = existing["id"]
    else:
        pid = conn.insert("INSERT INTO provider_profiles (category_id, headline, bio, hourly_rate_minor, city, lat, lng, service_radius_km, experience_years, is_active, user_id) VALUES (?,?,?,?,?,?,?,?,?,?,?) RETURNING id", (*data, user["id"]))
    conn.execute("DELETE FROM availability WHERE provider_id = ?", (pid,))
    for w in body.availability:
        conn.execute("INSERT INTO availability (provider_id, weekday, start_hour, end_hour) VALUES (?, ?, ?, ?)", (pid, w["weekday"], w["start_hour"], w["end_hour"]))
    return {"profile": own_profile(conn, user["id"])}


# ------------------------------------------------------------------ slots

def _active_provider(conn: Conn, provider_id: int) -> dict:
    row = conn.one("SELECT p.id, p.hourly_rate_minor FROM provider_profiles p WHERE p.id = ? AND p.is_active = ? AND NOT EXISTS (SELECT 1 FROM admin_account_controls ac WHERE ac.user_id=p.user_id AND ac.status='suspended')", (provider_id, True))
    if not row:
        raise not_found("Provider")
    return row


def check_bookable_date(day: date, now: Now) -> None:
    if day < now.date:
        raise bad_request("That date is in the past")
    if day > horizon(now):
        raise bad_request(f"You can book up to {MAX_ADVANCE_DAYS} days ahead")


def day_state(conn: Conn, provider_id: int, day: date) -> tuple[list[dict], set[int], bool]:
    """(working windows, hours held by live bookings, is it a day off) for one day."""
    windows = _windows(conn, provider_id)
    taken = {r["hour"] for r in conn.query("SELECT hour FROM booking_slots WHERE provider_id = ? AND date = ?", (provider_id, day))}
    off = conn.one("SELECT 1 AS x FROM time_off WHERE provider_id = ? AND date = ?", (provider_id, day)) is not None
    return windows, taken, off


def free_slots(conn: Conn, provider_id: int, day: date, now: Now, duration: int = 1) -> dict:
    _active_provider(conn, provider_id)
    check_bookable_date(day, now)
    windows, taken, off = day_state(conn, provider_id, day)
    starts = slotlib.free_starts(day, windows, taken, now, duration, off)
    return {"date": day.isoformat(), "durationHours": duration, "dayOff": off,
            "slots": [{"startHour": h, "label": slotlib.range_label(h, duration)} for h in starts]}


def calendar(conn: Conn, provider_id: int, now: Now, days: int, duration: int = 1) -> dict:
    """How many start times are free on each of the next `days` days (three queries in total, whatever `days` is)."""
    _active_provider(conn, provider_id)
    last = min(now.date + timedelta(days=days - 1), horizon(now))
    windows = _windows(conn, provider_id)
    taken: dict[date, set[int]] = {}
    for r in conn.query("SELECT date, hour FROM booking_slots WHERE provider_id = ? AND date BETWEEN ? AND ?", (provider_id, now.date, last)):
        taken.setdefault(as_date(r["date"]), set()).add(r["hour"])
    off = {as_date(r["date"]) for r in conn.query("SELECT date FROM time_off WHERE provider_id = ? AND date BETWEEN ? AND ?", (provider_id, now.date, last))}
    out, d = [], now.date
    while d <= last:
        out.append({"date": d.isoformat(), "free": len(slotlib.free_starts(d, windows, taken.get(d, set()), now, duration, d in off)), "dayOff": d in off})
        d += timedelta(days=1)
    return {"days": out}


# ------------------------------------------------------------------ days off

def list_time_off(conn: Conn, user: dict, now: Now) -> dict:
    pid = profile_row(conn, user)["id"]
    rows = conn.query("SELECT id, date, reason FROM time_off WHERE provider_id = ? AND date >= ? ORDER BY date", (pid, now.date))
    return {"timeOff": [{"id": r["id"], "date": day_iso(r["date"]), "reason": r["reason"]} for r in rows]}


def add_time_off(conn: Conn, user: dict, now: Now, day: date, reason: str | None) -> dict:
    pid = profile_row(conn, user)["id"]
    if day < now.date:
        raise bad_request("That date is in the past")
    if day > now.date + timedelta(days=365):
        raise bad_request("Days off can be set up to a year ahead")
    clash = conn.scalar("SELECT COUNT(*) FROM bookings WHERE provider_id = ? AND date = ? AND status IN ('pending', 'confirmed')", (pid, day))
    if clash:
        raise conflict(f"You already have {clash} booking(s) on {day.isoformat()}. Cancel them first, then mark the day off")
    try:
        new_id = conn.insert("INSERT INTO time_off (provider_id, date, reason) VALUES (?, ?, ?) RETURNING id", (pid, day, reason))
    except Exception as exc:
        if is_unique_violation(exc):
            raise conflict("That day is already marked as a day off") from None
        raise
    return {"timeOff": {"id": new_id, "date": day.isoformat(), "reason": reason}}


def remove_time_off(conn: Conn, user: dict, off_id: int) -> None:
    pid = profile_row(conn, user)["id"]
    if not conn.execute("DELETE FROM time_off WHERE id = ? AND provider_id = ?", (off_id, pid)):
        raise not_found("Day off")


# ------------------------------------------------------------------ earnings

def earnings(conn: Conn, user: dict, now: Now) -> dict:
    """Money a provider has billed (completed jobs), by month, plus what is still ahead. All amounts in paise."""
    pid = profile_row(conn, user)["id"]
    done = conn.query("SELECT date, rate_minor, hours_worked, duration_hours FROM bookings WHERE provider_id = ? AND status = 'completed'", (pid,))
    totals = {"jobs": 0, "hours": 0, "subtotalMinor": 0, "gstMinor": 0, "totalMinor": 0}
    months: dict[str, int] = {}
    for b in done:
        inv = pricing.compute_invoice(b["rate_minor"], b["hours_worked"] or b["duration_hours"])
        totals["jobs"] += 1
        totals["hours"] += inv["hours"]
        totals["subtotalMinor"] += inv["subtotalMinor"]; totals["gstMinor"] += inv["gstMinor"]; totals["totalMinor"] += inv["totalMinor"]
        key = day_iso(b["date"])[:7]
        months[key] = months.get(key, 0) + inv["subtotalMinor"]
    this_month = now.date.strftime("%Y-%m")
    series, y, m = [], now.date.year, now.date.month
    for _ in range(6):
        key = f"{y:04d}-{m:02d}"
        series.append({"month": key, "subtotalMinor": months.get(key, 0)})
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    series.reverse()
    ahead = conn.query("SELECT status, rate_minor, duration_hours FROM bookings WHERE provider_id = ? AND status IN ('pending', 'confirmed') AND date >= ?", (pid, now.date))
    confirmed = [b for b in ahead if b["status"] == "confirmed"]
    return {
        "totals": totals,
        "thisMonthSubtotalMinor": months.get(this_month, 0),
        "byMonth": series,
        "averageJobSubtotalMinor": totals["subtotalMinor"] // totals["jobs"] if totals["jobs"] else 0,
        "upcoming": {
            "pendingRequests": sum(1 for b in ahead if b["status"] == "pending"),
            "confirmedJobs": len(confirmed),
            "expectedSubtotalMinor": sum(b["rate_minor"] * b["duration_hours"] for b in confirmed),
        },
    }
