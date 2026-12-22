from __future__ import annotations

from ..db import Conn
from .common import iso

LIMIT = 50


def notify(conn: Conn, user_id: int, kind: str, title: str, body: str | None = None, booking_id: int | None = None) -> None:
    conn.execute("INSERT INTO notifications (user_id, kind, title, body, booking_id) VALUES (?, ?, ?, ?, ?)", (user_id, kind, title[:120], (body or "")[:300] or None, booking_id))


def _present(r: dict) -> dict:
    return {"id": r["id"], "kind": r["kind"], "title": r["title"], "body": r["body"], "bookingId": r["booking_id"], "read": r["read_at"] is not None, "createdAt": iso(r["created_at"])}


def unread_count(conn: Conn, user_id: int) -> int:
    return int(conn.scalar("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read_at IS NULL", (user_id,)))


def list_for(conn: Conn, user_id: int) -> dict:
    rows = conn.query("SELECT id, kind, title, body, booking_id, read_at, created_at FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, LIMIT))
    return {"notifications": [_present(r) for r in rows], "unread": unread_count(conn, user_id)}


def mark_read(conn: Conn, user_id: int, ids: list[int] | None) -> dict:
    """Marks the given notifications (or all of them when ids is None) as read. Only ever touches the caller's own rows."""
    if ids is None:
        conn.execute("UPDATE notifications SET read_at = CURRENT_TIMESTAMP WHERE user_id = ? AND read_at IS NULL", (user_id,))
    elif ids:
        marks = ",".join("?" * len(ids))
        conn.execute(f"UPDATE notifications SET read_at = CURRENT_TIMESTAMP WHERE user_id = ? AND read_at IS NULL AND id IN ({marks})", (user_id, *ids))
    return {"unread": unread_count(conn, user_id)}
