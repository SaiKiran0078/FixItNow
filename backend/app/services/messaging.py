"""Private booking conversations. Access is derived from the booking, never from client-supplied participants."""
from __future__ import annotations

from ..db import Conn
from ..errors import bad_request, forbidden, not_found
from .bookings import load_mine
from .common import iso
from .notifications import notify


def _conversation(conn: Conn, conversation_id: int, user_id: int) -> dict:
    row = conn.one(
        "SELECT c.*, b.status AS booking_status, p.user_id AS assigned_provider_user_id "
        "FROM conversations c JOIN bookings b ON b.id=c.booking_id "
        "JOIN provider_profiles p ON p.id=b.provider_id WHERE c.id=?",
        (conversation_id,),
    )
    if not row or user_id not in (row["customer_id"], row["provider_user_id"]):
        raise not_found("Conversation")
    return row


def start_for_booking(conn: Conn, user: dict, booking_id: int) -> dict:
    booking, _role = load_mine(conn, booking_id, user)
    if booking["status"] not in ("confirmed", "completed"):
        raise forbidden("Messaging becomes available after the professional confirms the booking")
    existing = conn.one("SELECT id FROM conversations WHERE booking_id=?", (booking_id,))
    if existing:
        return {"conversationId": existing["id"]}
    try:
        cid = conn.insert(
            "INSERT INTO conversations (booking_id, customer_id, provider_user_id) VALUES (?, ?, ?) RETURNING id",
            (booking_id, booking["customer_id"], booking["provider_user_id"]),
        )
    except Exception:
        # A simultaneous request may have created the unique conversation already.
        existing = conn.one("SELECT id FROM conversations WHERE booking_id=?", (booking_id,))
        if not existing:
            raise
        cid = existing["id"]
    return {"conversationId": cid}


def list_for_user(conn: Conn, user: dict) -> dict:
    rows = conn.query(
        "SELECT c.id, c.booking_id, c.updated_at, b.status AS booking_status, b.date, "
        "CASE WHEN c.customer_id=? THEN pu.name ELSE cu.name END AS other_name, "
        "CASE WHEN c.customer_id=? THEN 'provider' ELSE 'customer' END AS other_role, "
        "(SELECT m.body FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) AS last_message, "
        "(SELECT m.created_at FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) AS last_message_at, "
        "(SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id AND m.sender_user_id<>? AND m.read_at IS NULL) AS unread "
        "FROM conversations c JOIN bookings b ON b.id=c.booking_id "
        "JOIN provider_profiles p ON p.id=b.provider_id JOIN users pu ON pu.id=p.user_id JOIN users cu ON cu.id=b.customer_id "
        "WHERE c.customer_id=? OR c.provider_user_id=? ORDER BY COALESCE(c.updated_at,c.created_at) DESC, c.id DESC",
        (user["id"], user["id"], user["id"], user["id"], user["id"]),
    )
    return {"conversations": [{
        "id": r["id"], "bookingId": r["booking_id"], "bookingStatus": r["booking_status"],
        "date": str(r["date"]), "otherName": r["other_name"], "otherRole": r["other_role"],
        "lastMessage": r["last_message"], "lastMessageAt": iso(r["last_message_at"]), "unread": int(r["unread"] or 0),
    } for r in rows]}


def list_messages(conn: Conn, user: dict, conversation_id: int, after_id: int = 0) -> dict:
    _conversation(conn, conversation_id, user["id"])
    rows = conn.query(
        "SELECT id, sender_user_id, body, read_at, created_at FROM messages "
        "WHERE conversation_id=? AND id>? ORDER BY id ASC LIMIT 100",
        (conversation_id, after_id),
    )
    # Reading marks only messages sent by the other participant as read.
    conn.execute(
        "UPDATE messages SET read_at=CURRENT_TIMESTAMP WHERE conversation_id=? AND sender_user_id<>? AND read_at IS NULL",
        (conversation_id, user["id"]),
    )
    return {"messages": [{
        "id": r["id"], "senderId": r["sender_user_id"], "body": r["body"],
        "read": r["read_at"] is not None, "createdAt": iso(r["created_at"]),
        "mine": r["sender_user_id"] == user["id"],
    } for r in rows]}


def send_message(conn: Conn, user: dict, conversation_id: int, body: str) -> dict:
    conversation = _conversation(conn, conversation_id, user["id"])
    if conversation["booking_status"] not in ("confirmed", "completed"):
        raise forbidden("This conversation is no longer available")
    message = " ".join(str(body or "").split())
    if len(message) < 1 or len(message) > 2000:
        raise bad_request("Message must contain between 1 and 2,000 characters")
    message_id = conn.insert(
        "INSERT INTO messages (conversation_id, sender_user_id, body) VALUES (?, ?, ?) RETURNING id",
        (conversation_id, user["id"], message),
    )
    conn.execute("UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (conversation_id,))
    recipient = conversation["provider_user_id"] if user["id"] == conversation["customer_id"] else conversation["customer_id"]
    notify(conn, recipient, "new_message", "New booking message", message[:180], conversation["booking_id"])
    row = conn.one("SELECT id, sender_user_id, body, created_at FROM messages WHERE id=?", (message_id,))
    return {"message": {"id": row["id"], "senderId": row["sender_user_id"], "body": row["body"], "mine": True, "createdAt": iso(row["created_at"]), "read": False}}
