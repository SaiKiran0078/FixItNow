from __future__ import annotations

from ..db import Conn
from ..errors import forbidden
from . import providers


def _customer_only(user: dict) -> None:
    if user["role"] != "customer":
        raise forbidden("Only customers can save favourites")


def add(conn: Conn, user: dict, provider_id: int) -> dict:
    _customer_only(user)
    providers._active_provider(conn, provider_id)
    if not conn.one("SELECT 1 AS x FROM favourites WHERE user_id = ? AND provider_id = ?", (user["id"], provider_id)):
        conn.execute("INSERT INTO favourites (user_id, provider_id) VALUES (?, ?)", (user["id"], provider_id))
    return {"favourite": True}


def remove(conn: Conn, user: dict, provider_id: int) -> dict:
    _customer_only(user)
    conn.execute("DELETE FROM favourites WHERE user_id = ? AND provider_id = ?", (user["id"], provider_id))
    return {"favourite": False}


def list_mine(conn: Conn, user: dict) -> dict:
    _customer_only(user)
    rows = conn.query(providers.SELECT + " WHERE p.is_active = ? AND f.user_id IS NOT NULL ORDER BY f.created_at DESC, p.id DESC", (user["id"], True))
    return {"providers": [providers.present(r) for r in rows]}
