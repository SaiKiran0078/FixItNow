"""Quote requests, privacy-first job tracking and manually reviewed provider verification."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta

from ..db import Conn
from ..domain import geo
from ..errors import conflict, forbidden, not_found
from .bookings import load_mine
from .common import iso
from .notifications import notify


def _money_minor(value: float) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _quote(conn: Conn, row: dict) -> dict:
    return {
        "id": row["id"], "providerId": row["provider_id"], "providerName": row.get("provider_name"),
        "providerCity": row.get("provider_city"), "providerRating": float(row["provider_rating"]) if row.get("provider_rating") is not None else None,
        "amountMinor": row["amount_minor"], "message": row["message"], "estimatedDays": row["estimated_days"],
        "status": row["status"], "createdAt": iso(row["created_at"]),
    }


def _request_row(conn: Conn, request_id: int) -> dict | None:
    return conn.one(
        "SELECT r.*, c.slug AS category_slug, c.name AS category_name, c.icon AS category_icon, u.name AS customer_name "
        "FROM quote_requests r JOIN categories c ON c.id=r.category_id JOIN users u ON u.id=r.customer_id WHERE r.id=?",
        (request_id,),
    )


def _present_request(conn: Conn, row: dict, *, include_photos: bool = False, include_quotes: bool = False) -> dict:
    out = {
        "id": row["id"], "title": row["title"], "description": row["description"], "category": {
            "slug": row["category_slug"], "name": row["category_name"], "icon": row["category_icon"],
        }, "address": row["address"], "city": row["city"], "lat": row["lat"], "lng": row["lng"],
        "status": row["status"], "customerName": row["customer_name"], "createdAt": iso(row["created_at"]),
    }
    photos = conn.query("SELECT id, filename, content_type, data_base64, size_bytes FROM quote_request_photos WHERE request_id=? ORDER BY id", (row["id"],))
    out["photoCount"] = len(photos)
    if include_photos:
        out["photos"] = [{"id": p["id"], "filename": p["filename"], "contentType": p["content_type"],
                          "sizeBytes": p["size_bytes"], "dataUrl": f"data:{p['content_type']};base64,{p['data_base64']}"} for p in photos]
    if include_quotes:
        qrows = conn.query(
            "SELECT q.*, u.name AS provider_name, p.city AS provider_city, rv.avg_rating AS provider_rating "
            "FROM quotes q JOIN provider_profiles p ON p.id=q.provider_id JOIN users u ON u.id=p.user_id "
            "LEFT JOIN (SELECT provider_id, AVG(rating) AS avg_rating FROM reviews GROUP BY provider_id) rv ON rv.provider_id=p.id "
            "WHERE q.request_id=? ORDER BY CASE q.status WHEN 'accepted' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END, q.amount_minor, q.id",
            (row["id"],),
        )
        out["quotes"] = [_quote(conn, q) for q in qrows]
    return out


def _within_provider_area(profile: dict, request_row: dict) -> tuple[bool, float | None]:
    """Match by service-radius when both points exist; otherwise use exact city match."""
    if (request_row.get("lat") is not None and request_row.get("lng") is not None
            and profile.get("lat") is not None and profile.get("lng") is not None):
        distance = round(geo.haversine_km(profile["lat"], profile["lng"], request_row["lat"], request_row["lng"]), 1)
        return distance <= float(profile["service_radius_km"]), distance
    request_city_parts = {part.strip().casefold() for part in (request_row.get("city") or "").split(",") if part.strip()}
    provider_city = (profile.get("city") or "").strip().casefold()
    same_city = bool(provider_city and (provider_city in request_city_parts or provider_city == (request_row.get("city") or "").strip().casefold()))
    return same_city, None


def _provider_request_preview(presented: dict, *, disclose_address: bool = False) -> dict:
    """Do not reveal a customer's street address or exact pin before quote acceptance."""
    if not disclose_address:
        presented = {**presented, "address": "Full service address is shared after quote acceptance", "lat": None, "lng": None}
    return presented


def list_quote_requests(conn: Conn, user: dict) -> dict:
    if user["role"] == "customer":
        rows = conn.query(
            "SELECT r.*, c.slug AS category_slug, c.name AS category_name, c.icon AS category_icon, u.name AS customer_name "
            "FROM quote_requests r JOIN categories c ON c.id=r.category_id JOIN users u ON u.id=r.customer_id "
            "WHERE r.customer_id=? ORDER BY r.id DESC LIMIT 100", (user["id"],),
        )
        return {"requests": [_present_request(conn, r) for r in rows], "role": "customer"}

    profile = conn.one("SELECT id, category_id, lat, lng, city, service_radius_km FROM provider_profiles WHERE user_id=? AND is_active=?", (user["id"], True))
    if not profile:
        return {"requests": [], "role": "provider", "message": "Publish an active service profile to see matching quote requests."}
    rows = conn.query(
        "SELECT r.*, c.slug AS category_slug, c.name AS category_name, c.icon AS category_icon, u.name AS customer_name, "
        "q.id AS own_quote_id, q.status AS own_quote_status, q.amount_minor AS own_quote_amount "
        "FROM quote_requests r JOIN categories c ON c.id=r.category_id JOIN users u ON u.id=r.customer_id "
        "LEFT JOIN quotes q ON q.request_id=r.id AND q.provider_id=? "
        "WHERE r.category_id=? AND r.status='open' AND r.customer_id<>? ORDER BY r.id DESC LIMIT 100",
        (profile["id"], profile["category_id"], user["id"]),
    )
    result = []
    for row in rows:
        matches, distance = _within_provider_area(profile, row)
        if not matches:
            continue
        item = _provider_request_preview(_present_request(conn, row))
        item["distanceKm"] = distance
        item["ownQuote"] = None if row["own_quote_id"] is None else {"id": row["own_quote_id"], "status": row["own_quote_status"], "amountMinor": row["own_quote_amount"]}
        result.append(item)
    return {"requests": result, "role": "provider"}


def create_quote_request(conn: Conn, user: dict, body) -> dict:
    category = conn.one("SELECT id FROM categories WHERE slug=?", (body.categorySlug,))
    if not category:
        raise not_found("Service category")
    request_id = conn.insert(
        "INSERT INTO quote_requests (customer_id, category_id, title, description, address, city, lat, lng) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
        (user["id"], category["id"], body.title, body.description, body.address, body.city, body.lat, body.lng),
    )
    for photo in body.photos:
        conn.execute(
            "INSERT INTO quote_request_photos (request_id, filename, content_type, data_base64, size_bytes) VALUES (?, ?, ?, ?, ?)",
            (request_id, photo.filename, photo.contentType, photo.dataBase64, photo.size_bytes),
        )
    # Notify only active providers who can serve the area; never put a street address in notifications.
    recipients = conn.query(
        "SELECT user_id, lat, lng, city, service_radius_km FROM provider_profiles "
        "WHERE category_id=? AND is_active=? AND user_id<>?",
        (category["id"], True, user["id"]),
    )
    location_row = {"lat": body.lat, "lng": body.lng, "city": body.city}
    for recipient in recipients:
        matches, _ = _within_provider_area(recipient, location_row)
        if matches:
            notify(conn, recipient["user_id"], "quote_request", "New quote request", f"{body.title} · {body.city}")
    row = _request_row(conn, request_id)
    return {"request": _present_request(conn, row, include_photos=False, include_quotes=True)}


def get_quote_request(conn: Conn, user: dict, request_id: int) -> dict:
    row = _request_row(conn, request_id)
    if not row:
        raise not_found("Quote request")
    if user["role"] == "customer":
        if row["customer_id"] != user["id"]:
            raise not_found("Quote request")
    else:
        profile = conn.one("SELECT id, category_id, lat, lng, service_radius_km FROM provider_profiles WHERE user_id=?", (user["id"],))
        accepted_quote = False
        if profile:
            accepted_quote = bool(conn.scalar("SELECT COUNT(*) FROM quotes WHERE request_id=? AND provider_id=? AND status='accepted'", (request_id, profile["id"])))
        if not profile or profile["category_id"] != row["category_id"] or (row["status"] != "open" and not accepted_quote):
            raise not_found("Quote request")
        matches, _ = _within_provider_area(profile, row)
        if not matches:
            raise not_found("Quote request")
        presented = _present_request(conn, row, include_photos=True, include_quotes=False)
        return {"request": _provider_request_preview(presented, disclose_address=accepted_quote)}
    return {"request": _present_request(conn, row, include_photos=True, include_quotes=True)}


def submit_quote(conn: Conn, user: dict, request_id: int, body) -> dict:
    profile = conn.one("SELECT id, category_id, lat, lng, service_radius_km FROM provider_profiles WHERE user_id=? AND is_active=?", (user["id"], True))
    if not profile:
        raise forbidden("Publish an active professional profile before sending a quote")
    row = _request_row(conn, request_id)
    if not row or row["status"] != "open":
        raise not_found("Open quote request")
    if row["customer_id"] == user["id"] or row["category_id"] != profile["category_id"]:
        raise not_found("Quote request")
    matches, _ = _within_provider_area(profile, row)
    if not matches:
        raise not_found("Quote request")
    if conn.scalar("SELECT COUNT(*) FROM quotes WHERE request_id=? AND provider_id=?", (request_id, profile["id"])):
        raise conflict("You have already sent an estimate for this request")
    quote_id = conn.insert(
        "INSERT INTO quotes (request_id, provider_id, amount_minor, message, estimated_days) VALUES (?, ?, ?, ?, ?) RETURNING id",
        (request_id, profile["id"], _money_minor(body.amount), body.message, body.estimatedDays),
    )
    notify(conn, row["customer_id"], "quote_received", "A professional sent a quote", f"A professional responded to: {row['title']}")
    q = conn.one("SELECT q.*, u.name AS provider_name, p.city AS provider_city, NULL AS provider_rating FROM quotes q JOIN provider_profiles p ON p.id=q.provider_id JOIN users u ON u.id=p.user_id WHERE q.id=?", (quote_id,))
    return {"quote": _quote(conn, q)}


def accept_quote(conn: Conn, user: dict, request_id: int, quote_id: int) -> dict:
    row = _request_row(conn, request_id)
    if not row or row["customer_id"] != user["id"]:
        raise not_found("Quote request")
    if row["status"] != "open":
        raise conflict("This request is no longer open for quote acceptance")
    quote = conn.one("SELECT q.*, p.user_id AS provider_user_id, u.name AS provider_name FROM quotes q JOIN provider_profiles p ON p.id=q.provider_id JOIN users u ON u.id=p.user_id WHERE q.id=? AND q.request_id=?", (quote_id, request_id))
    if not quote or quote["status"] != "pending":
        raise not_found("Pending quote")
    claimed = conn.execute("UPDATE quote_requests SET status='awarded', awarded_quote_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='open'", (quote_id, request_id))
    if not claimed:
        raise conflict("Another estimate was accepted just before this action. Refresh the request")
    conn.execute("UPDATE quotes SET status='accepted', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'", (quote_id,))
    conn.execute("UPDATE quotes SET status='declined', updated_at=CURRENT_TIMESTAMP WHERE request_id=? AND id<>? AND status='pending'", (request_id, quote_id))
    notify(conn, quote["provider_user_id"], "quote_accepted", "Your quote was accepted", f"The customer accepted your estimate for {row['title']}.")
    return {"request": _present_request(conn, _request_row(conn, request_id), include_photos=True, include_quotes=True)}


def cancel_quote_request(conn: Conn, user: dict, request_id: int) -> dict:
    row = _request_row(conn, request_id)
    if not row or row["customer_id"] != user["id"]:
        raise not_found("Quote request")
    if row["status"] != "open":
        raise conflict("Only an open quote request can be cancelled")
    conn.execute("UPDATE quote_requests SET status='cancelled', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='open'", (request_id,))
    conn.execute("UPDATE quotes SET status='declined', updated_at=CURRENT_TIMESTAMP WHERE request_id=? AND status='pending'", (request_id,))
    return {"request": _present_request(conn, _request_row(conn, request_id), include_quotes=True)}


# ---------------------------------------------------------------- job progress and optional location sharing

_STAGE_ORDER = {"confirmed": 0, "on_the_way": 1, "arrived": 2, "completed": 3}


def _ensure_tracking(conn: Conn, booking_id: int, actor_id: int | None = None):
    exists = conn.one("SELECT booking_id FROM booking_tracking WHERE booking_id=?", (booking_id,))
    if not exists:
        conn.execute("INSERT INTO booking_tracking (booking_id, stage) VALUES (?, 'confirmed')", (booking_id,))
        conn.execute("INSERT INTO booking_tracking_events (booking_id, actor_user_id, stage, note) VALUES (?, ?, 'confirmed', 'Booking confirmed')", (booking_id, actor_id))


def get_tracking(conn: Conn, user: dict, booking_id: int) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if booking["status"] not in ("confirmed", "completed"):
        return {"tracking": {"bookingId": booking_id, "stage": "awaiting_confirmation", "shareLocation": False, "lat": None, "lng": None, "events": []}, "viewerRole": role}
    _ensure_tracking(conn, booking_id)
    current = conn.one("SELECT * FROM booking_tracking WHERE booking_id=?", (booking_id,))
    events = conn.query(
        "SELECT e.stage, e.note, e.created_at, u.name AS actor_name FROM booking_tracking_events e LEFT JOIN users u ON u.id=e.actor_user_id WHERE e.booking_id=? ORDER BY e.id",
        (booking_id,),
    )
    location_updated = current.get("location_updated_at")
    fresh_location = False
    if location_updated:
        if isinstance(location_updated, str):
            try:
                location_updated = datetime.fromisoformat(location_updated.replace("Z", "+00:00"))
            except ValueError:
                location_updated = None
        if location_updated:
            if location_updated.tzinfo is None:
                location_updated = location_updated.replace(tzinfo=timezone.utc)
            fresh_location = datetime.now(timezone.utc) - location_updated <= timedelta(seconds=60)
    sharing = bool(current["share_location"]) and booking["status"] == "confirmed" and fresh_location
    return {"tracking": {
        "bookingId": booking_id, "stage": current["stage"], "note": current["note"],
        "shareLocation": sharing, "lat": current["lat"] if sharing else None, "lng": current["lng"] if sharing else None,
        "updatedAt": iso(current["updated_at"]), "locationUpdatedAt": iso(current.get("location_updated_at")),
        "events": [{"stage": e["stage"], "note": e["note"], "actorName": e["actor_name"], "createdAt": iso(e["created_at"])} for e in events],
    }, "viewerRole": role}


def update_tracking(conn: Conn, user: dict, booking_id: int, body) -> dict:
    booking, role = load_mine(conn, booking_id, user)
    if role != "provider":
        raise forbidden("Only the assigned professional can update job progress or share their location")
    if booking["status"] != "confirmed":
        raise conflict("Job tracking is available while the booking is confirmed and in progress")
    _ensure_tracking(conn, booking_id, user["id"])
    current = conn.one("SELECT * FROM booking_tracking WHERE booking_id=?", (booking_id,))
    stage = body.stage or current["stage"]
    if body.stage:
        if _STAGE_ORDER[body.stage] < _STAGE_ORDER[current["stage"]] or _STAGE_ORDER[body.stage] > _STAGE_ORDER[current["stage"]] + 1:
            raise conflict("Move the job forward one stage at a time")
    share = bool(current["share_location"]) if body.shareLocation is None else body.shareLocation
    lat, lng = current["lat"], current["lng"]
    if body.lat is not None and body.lng is not None:
        if not share:
            raise conflict("Turn on location sharing before sending GPS coordinates")
        lat, lng = body.lat, body.lng
    if not share:
        lat = lng = None
    if share and lat is None:
        raise conflict("Share your current GPS position to enable location sharing")
    note = body.note if body.note is not None else current["note"]
    has_fresh_coordinates = body.lat is not None and body.lng is not None and share
    conn.execute(
        "UPDATE booking_tracking SET stage=?, note=?, share_location=?, lat=?, lng=?, "
        "location_updated_at=CASE WHEN ? THEN CURRENT_TIMESTAMP WHEN ? THEN location_updated_at ELSE NULL END, "
        "updated_at=CURRENT_TIMESTAMP WHERE booking_id=?",
        (stage, note, share, lat, lng, has_fresh_coordinates, share, booking_id),
    )
    if stage != current["stage"]:
        conn.execute("INSERT INTO booking_tracking_events (booking_id, actor_user_id, stage, note) VALUES (?, ?, ?, ?)", (booking_id, user["id"], stage, note))
        customer_id = booking["customer_id"]
        title = {"on_the_way": "Your professional is on the way", "arrived": "Your professional has arrived"}.get(stage, "Job updated")
        notify(conn, customer_id, "job_tracking", title, note or title, booking_id)
    return get_tracking(conn, user, booking_id)


def complete_tracking(conn: Conn, booking_id: int, actor_id: int | None):
    _ensure_tracking(conn, booking_id, actor_id)
    current = conn.one("SELECT stage FROM booking_tracking WHERE booking_id=?", (booking_id,))
    if current and current["stage"] != "completed":
        conn.execute("UPDATE booking_tracking SET stage='completed', share_location=?, lat=NULL, lng=NULL, location_updated_at=NULL, updated_at=CURRENT_TIMESTAMP WHERE booking_id=?", (False, booking_id))
        conn.execute("INSERT INTO booking_tracking_events (booking_id, actor_user_id, stage, note) VALUES (?, ?, 'completed', 'Job marked completed')", (booking_id, actor_id))


# ---------------------------------------------------------------- professional verification (reviewer-controlled badge)


def own_verification(conn: Conn, user: dict) -> dict | None:
    profile = conn.one("SELECT id FROM provider_profiles WHERE user_id=?", (user["id"],))
    if not profile:
        return None
    row = conn.one("SELECT * FROM provider_verifications WHERE provider_id=?", (profile["id"],))
    if not row:
        return None
    return _present_verification(row)


def _present_verification(row: dict) -> dict:
    return {"id": row["id"], "status": row["status"], "identityDocumentType": row["identity_document_type"],
            "identityName": row["identity_name"], "certificateTitle": row["certificate_title"],
            "certificateIssuer": row["certificate_issuer"], "experienceYears": row["experience_years"],
            "portfolioUrl": row["portfolio_url"], "reviewNote": row["review_note"],
            "submittedAt": iso(row["submitted_at"]), "reviewedAt": iso(row["reviewed_at"])}


def submit_verification(conn: Conn, user: dict, body) -> dict:
    profile = conn.one("SELECT id FROM provider_profiles WHERE user_id=?", (user["id"],))
    if not profile:
        raise forbidden("Create your professional profile before requesting verification")
    old = conn.one("SELECT id, status FROM provider_verifications WHERE provider_id=?", (profile["id"],))
    if old and old["status"] in ("pending", "verified"):
        raise conflict("Your verification is already pending or approved")
    values = (body.identityDocumentType, body.identityName, body.certificateTitle, body.certificateIssuer, body.experienceYears, body.portfolioUrl)
    if old:
        conn.execute(
            "UPDATE provider_verifications SET status='pending', identity_document_type=?, identity_name=?, certificate_title=?, certificate_issuer=?, experience_years=?, portfolio_url=?, review_note=NULL, submitted_at=CURRENT_TIMESTAMP, reviewed_at=NULL WHERE id=?",
            (*values, old["id"]),
        )
    else:
        conn.execute(
            "INSERT INTO provider_verifications (provider_id, identity_document_type, identity_name, certificate_title, certificate_issuer, experience_years, portfolio_url) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (profile["id"], *values),
        )
    return {"verification": own_verification(conn, user)}


def list_pending_verifications(conn: Conn) -> dict:
    rows = conn.query(
        "SELECT v.*, u.name AS provider_name, u.email AS provider_email, p.city, c.name AS category_name "
        "FROM provider_verifications v JOIN provider_profiles p ON p.id=v.provider_id JOIN users u ON u.id=p.user_id "
        "JOIN categories c ON c.id=p.category_id WHERE v.status='pending' ORDER BY v.submitted_at, v.id LIMIT 200"
    )
    return {"verifications": [{**_present_verification(r), "providerName": r["provider_name"], "providerEmail": r["provider_email"],
                               "providerCity": r["city"], "category": r["category_name"], "providerId": r["provider_id"]} for r in rows]}


def review_verification(conn: Conn, verification_id: int, reviewer_status: str, note: str | None) -> dict:
    row = conn.one(
        "SELECT v.*, p.user_id FROM provider_verifications v JOIN provider_profiles p ON p.id=v.provider_id WHERE v.id=?",
        (verification_id,),
    )
    if not row:
        raise not_found("Verification submission")
    if row["status"] != "pending":
        raise conflict("This verification has already been reviewed")
    conn.execute("UPDATE provider_verifications SET status=?, review_note=?, reviewed_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'", (reviewer_status, note, verification_id))
    title = "Professional verification approved" if reviewer_status == "verified" else "Professional verification needs attention"
    body = "Your profile now has a verified professional badge." if reviewer_status == "verified" else (note or "Please update your evidence and submit again.")
    notify(conn, row["user_id"], "verification_update", title, body)
    updated = conn.one("SELECT * FROM provider_verifications WHERE id=?", (verification_id,))
    return {"verification": _present_verification(updated)}
