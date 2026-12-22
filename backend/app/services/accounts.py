from __future__ import annotations

from ..db import Conn
from ..errors import bad_request, conflict, forbidden, unauthorized, unprocessable
from ..security import fingerprint, hash_password, sign_token, verify_password, verify_token
from .common import is_unique_violation

# Spent on "no such user" so it takes as long as "wrong password".
_DUMMY_HASH = hash_password("fixitnow-timing-equaliser")
COLUMNS = "id, name, email, role, phone, password_hash"


def public_user(row: dict) -> dict:
    return {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"], "phone": row["phone"]}


def _issue(settings, row: dict) -> dict:
    token = sign_token({"sub": str(row["id"]), "pv": fingerprint(row["password_hash"])}, settings.jwt_secret, settings.token_ttl_hours * 3600)
    return {"token": token, "user": public_user(row)}


def register(conn: Conn, settings, name: str, email: str, password: str, role: str, phone: str | None) -> dict:
    if conn.one("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (email,)):
        raise conflict("An account with this email already exists")
    password_hash = hash_password(password)
    try:
        user_id = conn.insert("INSERT INTO users (name, email, password_hash, role, phone) VALUES (?, ?, ?, ?, ?) RETURNING id", (name, email, password_hash, role, phone))
    except Exception as exc:  # two sign-ups with the same email at the same instant: the unique index lets one win
        if is_unique_violation(exc):
            raise conflict("An account with this email already exists") from None
        raise
    return _issue(settings, {"id": user_id, "name": name, "email": email, "role": role, "phone": phone, "password_hash": password_hash})


def login(conn: Conn, settings, email: str, password: str) -> dict:
    row = conn.one(f"SELECT {COLUMNS} FROM users WHERE LOWER(email) = LOWER(?)", (email,))
    valid = verify_password(password, row["password_hash"] if row else _DUMMY_HASH)
    if not row or not valid:  # one message for both, so attackers learn nothing
        raise unauthorized("Invalid email or password")
    control = conn.one("SELECT status,reason FROM admin_account_controls WHERE user_id=?", (row["id"],))
    if control and control["status"] == "suspended":
        raise forbidden("This account is temporarily suspended. Contact FixItNow support.")
    return _issue(settings, row)


def update_me(conn: Conn, user: dict, fields: dict) -> dict:
    if "phone" in fields and fields["phone"] is None and user["role"] == "provider":
        raise bad_request("Providers must keep a mobile number so customers can reach them")
    allowed = {k: fields[k] for k in ("name", "phone") if k in fields}
    if allowed:
        sets = ", ".join(f"{k} = ?" for k in allowed)
        conn.execute(f"UPDATE users SET {sets} WHERE id = ?", (*allowed.values(), user["id"]))
    row = conn.one(f"SELECT {COLUMNS} FROM users WHERE id = ?", (user["id"],))
    return {"user": public_user(row)}


def change_password(conn: Conn, settings, user_id: int, current: str, new: str) -> dict:
    """Changes the password and returns a fresh token. Tokens issued before the change stop working."""
    row = conn.one(f"SELECT {COLUMNS} FROM users WHERE id = ?", (user_id,))
    if not row or not verify_password(current, row["password_hash"]):
        raise unprocessable("Your current password is not correct")
    if current == new:
        raise unprocessable("Choose a password that is different from your current one")
    row["password_hash"] = hash_password(new)
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (row["password_hash"], user_id))
    return {"ok": True, **_issue(settings, row)}


def user_from_token(conn: Conn, settings, token: str) -> dict | None:
    payload = verify_token(token, settings.jwt_secret)
    if not payload:
        return None
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        return None
    row = conn.one(f"SELECT {COLUMNS} FROM users WHERE id = ?", (user_id,))
    if not row or payload.get("pv") != fingerprint(row["password_hash"]):
        return None
    control = conn.one("SELECT status FROM admin_account_controls WHERE user_id=?", (row["id"],))
    if control and control["status"] == "suspended":
        return None
    return public_user(row)
