"""FastAPI dependencies: database, signed-in user, role guards, "now" in the business time zone and rate limits."""
from __future__ import annotations

from fastapi import Depends, Header, Request

from .db import Database
from .domain.clock import Now, default_clock  # noqa: F401
from .errors import forbidden, unauthorized
from .services import accounts


def get_db(request: Request) -> Database:
    return request.app.state.db


def get_settings(request: Request):
    return request.app.state.settings


def get_now(request: Request) -> Now:
    return request.app.state.clock()


def _client_ip(request: Request) -> str:
    if request.app.state.settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _user_from_header(request: Request, db: Database, authorization: str | None) -> dict | None:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    with db.session() as conn:
        return accounts.user_from_token(conn, request.app.state.settings, token)


def optional_user(request: Request, authorization: str | None = Header(default=None), db: Database = Depends(get_db)) -> dict | None:
    return _user_from_header(request, db, authorization)


def require_user(request: Request, authorization: str | None = Header(default=None), db: Database = Depends(get_db)) -> dict:
    user = _user_from_header(request, db, authorization)
    if user is None:
        raise unauthorized()
    return user


def require_provider(user: dict = Depends(require_user)) -> dict:
    if user["role"] != "provider":
        raise forbidden("Only providers can do this")
    return user


def require_customer(user: dict = Depends(require_user)) -> dict:
    if user["role"] != "customer":
        raise forbidden("Only customers can do this")
    return user


def auth_limit(request: Request) -> None:
    request.app.state.auth_limiter.check(_client_ip(request))
