"""Customer-owned saved service addresses."""
from __future__ import annotations
from ..db import Conn
from ..errors import not_found
from ..services.common import iso


def _present(r):
    return {"id": r["id"], "label": r["label"], "address": r["address"], "city": r["city"],
            "postalCode": r["postal_code"], "landmark": r["landmark"], "lat": r["lat"], "lng": r["lng"],
            "isDefault": bool(r["is_default"]), "createdAt": iso(r["created_at"])}


def list_mine(conn: Conn, user):
    rows = conn.query("SELECT * FROM saved_addresses WHERE user_id=? ORDER BY is_default DESC, id DESC", (user["id"],))
    return {"addresses": [_present(r) for r in rows]}


def create(conn: Conn, user, body):
    if body.isDefault:
        conn.execute("UPDATE saved_addresses SET is_default=FALSE WHERE user_id=?", (user["id"],))
    aid = conn.insert(
        "INSERT INTO saved_addresses (user_id,label,address,city,postal_code,landmark,lat,lng,is_default) "
        "VALUES (?,?,?,?,?,?,?,?,?) RETURNING id",
        (user["id"], body.label, body.address, body.city, body.postalCode, body.landmark, body.lat, body.lng, body.isDefault),
    )
    return {"address": _present(conn.one("SELECT * FROM saved_addresses WHERE id=? AND user_id=?", (aid, user["id"])))}


def update(conn: Conn, user, address_id: int, body):
    current = conn.one("SELECT * FROM saved_addresses WHERE id=? AND user_id=?", (address_id, user["id"]))
    if not current:
        raise not_found("Saved address")
    if body.isDefault:
        conn.execute("UPDATE saved_addresses SET is_default=FALSE WHERE user_id=?", (user["id"],))
    conn.execute(
        "UPDATE saved_addresses SET label=?,address=?,city=?,postal_code=?,landmark=?,lat=?,lng=?,is_default=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?",
        (body.label, body.address, body.city, body.postalCode, body.landmark, body.lat, body.lng, body.isDefault, address_id, user["id"]),
    )
    return {"address": _present(conn.one("SELECT * FROM saved_addresses WHERE id=? AND user_id=?", (address_id, user["id"])))}


def remove(conn: Conn, user, address_id: int):
    changed = conn.execute("DELETE FROM saved_addresses WHERE id=? AND user_id=?", (address_id, user["id"]))
    if not changed:
        raise not_found("Saved address")
    return {"ok": True}
