"""Every API endpoint. Handlers stay thin: validate (schemas), call a service, return plain dicts.
Each handler opens its own database session, so its changes are committed before the response is sent."""
from __future__ import annotations

from typing import Annotated
import hmac

from fastapi import APIRouter, Depends, Header, Path, Request, Response

from . import schemas, validation
from .db import Database
from .deps import auth_limit, get_db, get_now, get_settings, optional_user, require_customer, require_provider, require_user
from .domain.clock import MAX_ADVANCE_DAYS, Now
from .domain.pricing import GST_PERCENT
from .services import accounts, addresses, admin, bookings, catalog, disputes, favourites, messaging, notifications, payments, payouts, providers, reviews, workflows

router = APIRouter(prefix="/api")
Id = Annotated[int, Path(ge=1, le=2147483647)]  # /providers/abc and /providers/0 are answered with 404 by the app


def _qs(request: Request) -> dict:
    return dict(request.query_params)


@router.get("/health")
def health(db: Database = Depends(get_db)):
    db.ping()
    return {"status": "ok"}


@router.get("/meta")
def meta(settings=Depends(get_settings), now: Now = Depends(get_now)):
    """Rules the client needs so it never disagrees with the server about "today" or the booking limits."""
    return {"timezone": settings.timezone, "today": now.date.isoformat(), "hour": now.hour, "maxAdvanceDays": MAX_ADVANCE_DAYS,
            "maxDurationHours": schemas.MAX_DURATION, "gstPercent": GST_PERCENT, "cancelCutoffHours": settings.cancel_cutoff_hours,
            "paymentsEnabled": bool(settings.razorpay_key_id and settings.razorpay_key_secret and settings.razorpay_webhook_secret)}


# ---------------------------------------------------------------- accounts

@router.post("/auth/register", status_code=201, dependencies=[Depends(auth_limit)])
def register(body: schemas.RegisterIn, db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return accounts.register(conn, settings, body.name, body.email, body.password, body.role, body.phone)


@router.post("/auth/login", dependencies=[Depends(auth_limit)])
def login(body: schemas.LoginIn, db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return accounts.login(conn, settings, body.email, body.password)


@router.get("/auth/me")
def me(user: dict = Depends(require_user)):
    return {"user": user}


@router.patch("/auth/me")
def update_me(body: schemas.UpdateMeIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return accounts.update_me(conn, user, body.fields)


@router.post("/auth/change-password", dependencies=[Depends(auth_limit)])
def change_password(body: schemas.PasswordIn, user: dict = Depends(require_user), db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return accounts.change_password(conn, settings, user["id"], body.currentPassword, body.newPassword)


# ---------------------------------------------------------------- catalogue and search

@router.get("/categories")
def categories(db: Database = Depends(get_db)):
    with db.session() as conn:
        return catalog.list_categories(conn)


@router.get("/providers")
def search_providers(request: Request, user: dict | None = Depends(optional_user), db: Database = Depends(get_db)):
    params = schemas.parse_search(_qs(request))
    with db.session() as conn:
        return providers.search(conn, params, user)


# "me" routes are declared before /providers/{id} so "me" is never read as an id.
@router.get("/providers/me")
def my_profile(user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return {"profile": providers.own_profile(conn, user["id"])}


@router.put("/providers/me")
def save_my_profile(body: schemas.ProfileIn, user: dict = Depends(require_provider), db: Database = Depends(get_db), now: Now = Depends(get_now)):
    with db.session() as conn:
        return providers.save_profile(conn, user, now, body)


@router.get("/providers/me/earnings")
def my_earnings(user: dict = Depends(require_provider), db: Database = Depends(get_db), now: Now = Depends(get_now)):
    with db.session() as conn:
        return providers.earnings(conn, user, now)


@router.get("/providers/me/payouts")
def my_payouts(user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return payouts.list_for_provider(conn, user)


@router.get("/providers/me/time-off")
def my_time_off(user: dict = Depends(require_provider), db: Database = Depends(get_db), now: Now = Depends(get_now)):
    with db.session() as conn:
        return providers.list_time_off(conn, user, now)


@router.post("/providers/me/time-off", status_code=201)
def add_time_off(body: schemas.TimeOffIn, user: dict = Depends(require_provider), db: Database = Depends(get_db), now: Now = Depends(get_now)):
    with db.session() as conn:
        return providers.add_time_off(conn, user, now, body.date, body.reason)


@router.delete("/providers/me/time-off/{off_id}", status_code=204)
def remove_time_off(off_id: Id, user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        providers.remove_time_off(conn, user, off_id)
    return Response(status_code=204)


@router.get("/providers/me/verification")
def my_verification(user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return {"verification": workflows.own_verification(conn, user)}


@router.post("/providers/me/verification", status_code=201)
def submit_my_verification(body: schemas.ProviderVerificationIn, user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.submit_verification(conn, user, body)


@router.get("/providers/{provider_id}")
def provider_detail(provider_id: Id, user: dict | None = Depends(optional_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return providers.detail(conn, provider_id, user)


@router.get("/providers/{provider_id}/slots")
def provider_slots(provider_id: Id, request: Request, db: Database = Depends(get_db), now: Now = Depends(get_now)):
    q = schemas.parse_slots(_qs(request))
    with db.session() as conn:
        return providers.free_slots(conn, provider_id, q["date"], now, q["duration"])


@router.get("/providers/{provider_id}/calendar")
def provider_calendar(provider_id: Id, request: Request, db: Database = Depends(get_db), now: Now = Depends(get_now)):
    q = schemas.parse_calendar(_qs(request))
    with db.session() as conn:
        return providers.calendar(conn, provider_id, now, q["days"], q["duration"])


# ---------------------------------------------------------------- favourites

@router.get("/favourites")
def my_favourites(user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return favourites.list_mine(conn, user)


@router.put("/favourites/{provider_id}")
def add_favourite(provider_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return favourites.add(conn, user, provider_id)


@router.delete("/favourites/{provider_id}")
def remove_favourite(provider_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return favourites.remove(conn, user, provider_id)


# ---------------------------------------------------------------- quote requests and estimates

@router.get("/quote-requests")
def list_quote_requests(user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.list_quote_requests(conn, user)


@router.post("/quote-requests", status_code=201)
def create_quote_request(body: schemas.QuoteRequestIn, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.create_quote_request(conn, user, body)


@router.get("/quote-requests/{request_id}")
def get_quote_request(request_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.get_quote_request(conn, user, request_id)


@router.post("/quote-requests/{request_id}/quotes", status_code=201)
def submit_quote(request_id: Id, body: schemas.QuoteOfferIn, user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.submit_quote(conn, user, request_id, body)


@router.post("/quote-requests/{request_id}/quotes/{quote_id}/accept")
def accept_quote(request_id: Id, quote_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.accept_quote(conn, user, request_id, quote_id)


@router.post("/quote-requests/{request_id}/cancel")
def cancel_quote_request(request_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.cancel_quote_request(conn, user, request_id)


# ---------------------------------------------------------------- bookings

@router.post("/bookings", status_code=201)
def create_booking(body: schemas.BookingIn, user: dict = Depends(require_user), db: Database = Depends(get_db), now: Now = Depends(get_now), settings=Depends(get_settings)):
    with db.session() as conn:
        return bookings.create(conn, user, now, body, settings.cancel_cutoff_hours)


@router.get("/bookings")
def list_bookings(request: Request, user: dict = Depends(require_user), db: Database = Depends(get_db), now: Now = Depends(get_now), settings=Depends(get_settings)):
    q = schemas.parse_booking_list(_qs(request))
    with db.session() as conn:
        return bookings.list_mine(conn, user, now, settings.cancel_cutoff_hours, q["status"], q["limit"])


@router.get("/bookings/{booking_id}")
def get_booking(booking_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db), now: Now = Depends(get_now), settings=Depends(get_settings)):
    with db.session() as conn:
        return bookings.get(conn, user, booking_id, now, settings.cancel_cutoff_hours)


@router.get("/bookings/{booking_id}/tracking")
def get_booking_tracking(booking_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.get_tracking(conn, user, booking_id)


@router.patch("/bookings/{booking_id}/tracking")
def update_booking_tracking(booking_id: Id, body: schemas.TrackingUpdateIn, user: dict = Depends(require_provider), db: Database = Depends(get_db)):
    with db.session() as conn:
        return workflows.update_tracking(conn, user, booking_id, body)


@router.patch("/bookings/{booking_id}/status")
def booking_action(booking_id: Id, body: schemas.ActionIn, user: dict = Depends(require_user), db: Database = Depends(get_db), now: Now = Depends(get_now), settings=Depends(get_settings)):
    with db.session() as conn:
        result = bookings.act(conn, user, booking_id, now, settings.cancel_cutoff_hours, body.action, body.hoursWorked, body.reason)
        if body.action == "complete":
            payouts.sync_for_booking(conn, booking_id, settings.platform_commission_bps)
        return result


@router.post("/bookings/{booking_id}/disputes", status_code=201)
def open_booking_dispute(booking_id: Id, body: schemas.DisputeIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return disputes.create(conn, user, booking_id, body.reason, body.description)


@router.get("/disputes")
def list_my_disputes(user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return disputes.list_mine(conn, user)


@router.get("/disputes/{dispute_id}")
def get_my_dispute(dispute_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return disputes.get_mine(conn, user, dispute_id)


@router.get("/bookings/{booking_id}/refunds")
def list_booking_refunds(booking_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return payments.list_refunds_for_booking(conn, user, booking_id)


@router.post("/bookings/{booking_id}/refunds", status_code=201)
def request_booking_refund(booking_id: Id, body: schemas.RefundRequestIn, user: dict = Depends(require_customer), db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return payments.request_refund(conn, user, booking_id, body.amountMinor, body.reason, settings.platform_commission_bps)


@router.get("/bookings/{booking_id}/invoice")
def booking_invoice(booking_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db), now: Now = Depends(get_now)):
    with db.session() as conn:
        return bookings.invoice(conn, user, booking_id, now)


@router.post("/bookings/{booking_id}/review", status_code=201)
def review_booking(booking_id: Id, body: schemas.ReviewIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return reviews.add_review(conn, user, booking_id, body.rating, body.comment)


@router.post("/bookings/{booking_id}/review/reply", status_code=201)
def reply_to_review(booking_id: Id, body: schemas.ReplyIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return reviews.reply(conn, user, booking_id, body.reply)


# ---------------------------------------------------------------- reviewer-only verification queue

def _require_review_token(settings, token: str | None):
    expected = settings.admin_review_token or ""
    if not expected or not token or not hmac.compare_digest(expected, token):
        from .errors import forbidden
        raise forbidden("Verification review access is not configured or the review token is invalid")


@router.get("/admin/verifications/pending")
def pending_verifications(x_review_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_review_token(settings, x_review_token)
    with db.session() as conn:
        return workflows.list_pending_verifications(conn)


@router.patch("/admin/verifications/{verification_id}")
def review_verification(verification_id: Id, body: schemas.VerificationReviewIn, x_review_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_review_token(settings, x_review_token)
    with db.session() as conn:
        result = workflows.review_verification(conn, verification_id, body.status, body.reviewNote)
        conn.execute("INSERT INTO admin_audit_logs (action,subject_type,subject_id,note) VALUES (?,?,?,?)",
                     (f"verification_{body.status}", "provider_verification", verification_id, body.reviewNote or "Reviewed"))
        return result


# ---------------------------------------------------------------- private messaging

@router.post("/bookings/{booking_id}/conversation", status_code=201)
def start_booking_conversation(booking_id: Id, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return messaging.start_for_booking(conn, user, booking_id)


@router.get("/conversations")
def list_conversations(user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return messaging.list_for_user(conn, user)


@router.get("/conversations/{conversation_id}/messages")
def list_messages(conversation_id: Id, request: Request, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    after_id = schemas._wrap(lambda: validation.integer(request.query_params.get("afterId", 0), "afterId", min=0, max=2147483647, required=False, default=0))
    with db.session() as conn:
        return messaging.list_messages(conn, user, conversation_id, after_id)


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def send_message(conversation_id: Id, body: schemas.MessageIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return messaging.send_message(conn, user, conversation_id, body.body)


# ---------------------------------------------------------------- saved customer addresses

@router.get("/addresses")
def list_saved_addresses(user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return addresses.list_mine(conn, user)


@router.post("/addresses", status_code=201)
def create_saved_address(body: schemas.SavedAddressIn, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return addresses.create(conn, user, body)


@router.put("/addresses/{address_id}")
def update_saved_address(address_id: Id, body: schemas.SavedAddressIn, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return addresses.update(conn, user, address_id, body)


@router.delete("/addresses/{address_id}")
def delete_saved_address(address_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return addresses.remove(conn, user, address_id)


# ---------------------------------------------------------------- payment gateway (Razorpay; inactive until server-side credentials are configured)

@router.get("/bookings/{booking_id}/payments")
def list_booking_payments(booking_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db)):
    with db.session() as conn:
        return payments.list_for_booking(conn, user, booking_id)


@router.post("/bookings/{booking_id}/payments/razorpay/order", status_code=201)
def create_payment_order(booking_id: Id, user: dict = Depends(require_customer), db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return payments.create_order(conn, user, booking_id, settings)


@router.post("/payments/razorpay/verify")
def verify_payment(body: schemas.PaymentVerifyIn, user: dict = Depends(require_customer), db: Database = Depends(get_db), settings=Depends(get_settings)):
    with db.session() as conn:
        return payments.verify_checkout(conn, user, body, settings)


@router.post("/payments/razorpay/webhook")
async def razorpay_webhook(request: Request, x_razorpay_signature: str | None = Header(default=None), x_razorpay_event_id: str | None = Header(default=None), db: Database = Depends(get_db), settings=Depends(get_settings)):
    raw = await request.body()
    if len(raw) > 256_000:
        from .errors import bad_request
        raise bad_request("Payment webhook payload is too large")
    with db.session() as conn:
        return payments.handle_webhook(conn, raw, x_razorpay_signature, x_razorpay_event_id, settings)


# ---------------------------------------------------------------- operational admin dashboard (separate high-entropy token, never a public account role)

def _require_admin_dashboard(settings, token: str | None):
    expected = settings.admin_dashboard_token or ""
    if not expected or not token or not hmac.compare_digest(expected, token):
        from .errors import forbidden
        raise forbidden("Admin dashboard access is not configured or the token is invalid")


@router.get("/admin/dashboard")
def admin_dashboard(x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        return {**admin.overview(conn), **admin.recent_bookings(conn), **admin.audit_log(conn)}


# ---------------------------------------------------------------- notifications

def _admin_audit(conn: Database | object, action: str, subject_type: str, subject_id: int | None, note: str | None):
    conn.execute("INSERT INTO admin_audit_logs (action,subject_type,subject_id,note) VALUES (?,?,?,?)",
                 (action[:80], subject_type[:40], subject_id, (note or "")[:500] or None))


def _admin_limit(request: Request) -> int:
    return schemas._wrap(lambda: validation.integer(request.query_params.get("limit", 100), "limit", min=1, max=200, required=False, default=100))


@router.get("/admin/users")
def admin_users(request: Request, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    q = request.query_params.get("q", "").strip()[:80] or None
    role = request.query_params.get("role")
    status = request.query_params.get("status")
    with db.session() as conn:
        return admin.list_users(conn, q, role, status, _admin_limit(request))


@router.patch("/admin/users/{user_id}/status")
def admin_set_user_status(user_id: Id, body: schemas.AdminUserStatusIn, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = admin.set_user_status(conn, user_id, body.status, body.reason)
        _admin_audit(conn, f"user_{body.status}", "user", user_id, body.reason)
        return result


@router.get("/admin/bookings")
def admin_bookings(request: Request, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        return admin.list_bookings(conn, request.query_params.get("status"), _admin_limit(request))


@router.post("/admin/bookings/{booking_id}/cancel")
def admin_cancel_booking(booking_id: Id, body: schemas.AdminBookingCancelIn, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = admin.cancel_booking(conn, booking_id, body.reason)
        _admin_audit(conn, "booking_cancelled", "booking", booking_id, body.reason)
        return result


@router.get("/admin/disputes")
def admin_disputes(request: Request, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        return admin.list_disputes(conn, request.query_params.get("status"), _admin_limit(request))


@router.patch("/admin/disputes/{dispute_id}")
def admin_update_dispute(dispute_id: Id, body: schemas.AdminDisputeUpdateIn, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = admin.update_dispute(conn, dispute_id, body.status, body.resolutionNote or "")
        _admin_audit(conn, f"dispute_{body.status}", "dispute", dispute_id, body.resolutionNote)
        return result


@router.get("/admin/refunds")
def admin_refunds(request: Request, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        return admin.list_refunds(conn, request.query_params.get("status"), _admin_limit(request))


@router.patch("/admin/refunds/{refund_id}")
def admin_update_refund(refund_id: Id, body: schemas.AdminRefundActionIn, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = admin.action_refund(conn, refund_id, body.action, body.note, body.externalReference, settings.platform_commission_bps)
        _admin_audit(conn, f"refund_{body.action}", "refund", refund_id, body.note or body.externalReference)
        return result


@router.post("/admin/refunds/{refund_id}/process")
def admin_process_refund(refund_id: Id, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = payments.process_refund_gateway(conn, refund_id, settings, settings.platform_commission_bps)
        _admin_audit(conn, "refund_gateway_process", "refund", refund_id, result.get("gatewayStatus"))
        return result


@router.get("/admin/payouts")
def admin_payouts(request: Request, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        return admin.list_payouts(conn, request.query_params.get("status"), _admin_limit(request))


@router.patch("/admin/payouts/{payout_id}")
def admin_update_payout(payout_id: Id, body: schemas.AdminPayoutActionIn, x_admin_token: str | None = Header(default=None), settings=Depends(get_settings), db: Database = Depends(get_db)):
    _require_admin_dashboard(settings, x_admin_token)
    with db.session() as conn:
        result = admin.action_payout(conn, payout_id, body.action, body.transferReference, body.note, settings.platform_commission_bps)
        _admin_audit(conn, f"payout_{body.action}", "payout", payout_id, body.note or body.transferReference)
        return result


@router.get("/notifications")
def my_notifications(user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return notifications.list_for(conn, user["id"])


@router.post("/notifications/read")
def read_notifications(body: schemas.MarkReadIn, user: dict = Depends(require_user), db: Database = Depends(get_db)):
    with db.session() as conn:
        return notifications.mark_read(conn, user["id"], body.ids)
