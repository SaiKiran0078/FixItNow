"""Request bodies and query-string parsers. Every field is checked by app.validation so messages read well in the UI.
Body fields use the camelCase names of the JSON API on purpose."""
from __future__ import annotations

from typing import Any
import base64
import binascii
import re
from urllib.parse import urlparse

from pydantic import BaseModel, ValidationError, field_validator, model_validator

from . import validation as v
from .domain.flow import ACTION_NAMES
from .errors import unprocessable

SORTS = ("distance", "rating", "price", "price_desc", "experience", "jobs")
MAX_DURATION = 8


class Body(BaseModel):
    model_config = {"extra": "ignore", "validate_default": True}


def _name(x): return v.text(x, "Name", min=2, max=100)


class RegisterIn(Body):
    name: Any = None
    email: Any = None
    password: Any = None
    role: Any = None
    phone: Any = None

    @field_validator("name", mode="before")
    @classmethod
    def _n(cls, x): return _name(x)

    @field_validator("email", mode="before")
    @classmethod
    def _e(cls, x): return v.email(x)

    @field_validator("password", mode="before")
    @classmethod
    def _p(cls, x): return v.text(x, "Password", min=8, max=128, trim=False)

    @field_validator("role", mode="before")
    @classmethod
    def _r(cls, x): return v.one_of(x, "Role", ("customer", "provider"), required=False, default="customer")  # never "admin"

    @field_validator("phone", mode="before")
    @classmethod
    def _ph(cls, x): return v.phone(x, required=False)

    @model_validator(mode="after")
    def _provider_needs_phone(self):
        if self.role == "provider" and not self.phone:
            raise ValueError("Providers must add a mobile number so customers can reach them")
        return self


class LoginIn(Body):
    email: Any = None
    password: Any = None

    @field_validator("email", mode="before")
    @classmethod
    def _e(cls, x): return v.email(x)

    @field_validator("password", mode="before")
    @classmethod
    def _p(cls, x): return v.text(x, "Password", max=128, trim=False)


class UpdateMeIn(Body):
    name: Any = None
    phone: Any = None

    @model_validator(mode="before")
    @classmethod
    def _shape(cls, data):
        if not isinstance(data, dict):
            return {}
        out = {}
        if "name" in data:
            out["name"] = _name(data["name"])
        if "phone" in data:  # explicit null removes the number (customers only, checked in the service)
            out["phone"] = v.phone(data["phone"], required=False)
        if not out:
            raise ValueError("Nothing to update")
        return out

    @property
    def fields(self) -> dict:
        return {k: getattr(self, k) for k in self.model_fields_set}


class PasswordIn(Body):
    currentPassword: Any = None
    newPassword: Any = None

    @field_validator("currentPassword", mode="before")
    @classmethod
    def _c(cls, x): return v.text(x, "Current password", max=128, trim=False)

    @field_validator("newPassword", mode="before")
    @classmethod
    def _n(cls, x): return v.text(x, "New password", min=8, max=128, trim=False)


class WindowIn(Body):
    weekday: Any = None
    startHour: Any = None
    endHour: Any = None

    @field_validator("weekday", mode="before")
    @classmethod
    def _w(cls, x): return v.integer(x, "Weekday", min=0, max=6)

    @field_validator("startHour", mode="before")
    @classmethod
    def _s(cls, x): return v.integer(x, "Start hour", min=0, max=23)

    @field_validator("endHour", mode="before")
    @classmethod
    def _e(cls, x): return v.integer(x, "End hour", min=1, max=24)

    @model_validator(mode="after")
    def _order(self):
        if self.endHour <= self.startHour:
            raise ValueError("End hour must be after start hour")
        return self


class ProfileIn(Body):
    categorySlug: Any = None
    headline: Any = None
    bio: Any = None
    hourlyRate: Any = None
    city: Any = None
    lat: Any = None
    lng: Any = None
    serviceRadiusKm: Any = None
    experienceYears: Any = None
    isActive: Any = None
    availability: Any = None

    @field_validator("categorySlug", mode="before")
    @classmethod
    def _c(cls, x): return v.text(x, "Category", max=40)

    @field_validator("headline", mode="before")
    @classmethod
    def _h(cls, x): return v.text(x, "Headline", min=5, max=120)

    @field_validator("bio", mode="before")
    @classmethod
    def _b(cls, x): return v.optional_text(x, "Bio", max=1000)

    @field_validator("hourlyRate", mode="before")
    @classmethod
    def _r(cls, x): return v.number(x, "Hourly rate", min=50, max=100000, decimals=2)

    @field_validator("city", mode="before")
    @classmethod
    def _ci(cls, x): return v.text(x, "City", min=2, max=80)

    @field_validator("lat", mode="before")
    @classmethod
    def _la(cls, x): return v.number(x, "Latitude", min=-90, max=90)

    @field_validator("lng", mode="before")
    @classmethod
    def _ln(cls, x): return v.number(x, "Longitude", min=-180, max=180)

    @field_validator("serviceRadiusKm", mode="before")
    @classmethod
    def _sr(cls, x): return v.integer(x, "Service radius", min=1, max=100, required=False, default=10)

    @field_validator("experienceYears", mode="before")
    @classmethod
    def _ey(cls, x): return v.integer(x, "Experience", min=0, max=60, required=False, default=0)

    @field_validator("isActive", mode="before")
    @classmethod
    def _ia(cls, x): return v.boolean(x, "Active", default=True)

    @field_validator("availability", mode="before")
    @classmethod
    def _av(cls, x):
        if x is None:
            raise ValueError("Working hours are required")
        if not isinstance(x, list) or len(x) > 7:
            raise ValueError("Working hours must be a list with at most one window per weekday")
        windows = [_window(w) for w in x]
        if len({w.weekday for w in windows}) != len(windows):
            raise ValueError("Only one working window per weekday is allowed")
        return [{"weekday": w.weekday, "start_hour": w.startHour, "end_hour": w.endHour} for w in windows]


def _window(w) -> WindowIn:
    if not isinstance(w, dict):
        raise ValueError("Each working window needs weekday, startHour and endHour")
    try:
        return WindowIn.model_validate(w)
    except ValidationError as e:  # report just the first problem, in plain words
        raise ValueError(str(e.errors()[0]["msg"]).removeprefix("Value error, ")) from None


class TimeOffIn(Body):
    date: Any = None
    reason: Any = None

    @field_validator("date", mode="before")
    @classmethod
    def _d(cls, x): return v.iso_date(x, "Date")

    @field_validator("reason", mode="before")
    @classmethod
    def _r(cls, x): return v.optional_text(x, "Reason", max=120)


class BookingIn(Body):
    providerId: Any = None
    date: Any = None
    startHour: Any = None
    durationHours: Any = None
    address: Any = None
    notes: Any = None

    @field_validator("providerId", mode="before")
    @classmethod
    def _p(cls, x): return v.integer(x, "Provider", min=1, max=2147483647)

    @field_validator("date", mode="before")
    @classmethod
    def _d(cls, x): return v.iso_date(x, "Date")

    @field_validator("startHour", mode="before")
    @classmethod
    def _s(cls, x): return v.integer(x, "Start hour", min=0, max=23)

    @field_validator("durationHours", mode="before")
    @classmethod
    def _du(cls, x): return v.integer(x, "Duration", min=1, max=MAX_DURATION, required=False, default=1)

    @field_validator("address", mode="before")
    @classmethod
    def _a(cls, x): return v.text(x, "Address", min=5, max=255)

    @field_validator("notes", mode="before")
    @classmethod
    def _n(cls, x): return v.optional_text(x, "Notes", max=1000)


class ActionIn(Body):
    action: Any = None
    hoursWorked: Any = None
    reason: Any = None

    @field_validator("action", mode="before")
    @classmethod
    def _a(cls, x): return v.one_of(x, "Action", ACTION_NAMES)

    @field_validator("hoursWorked", mode="before")
    @classmethod
    def _h(cls, x): return v.integer(x, "Hours worked", min=1, max=12, required=False, default=None)

    @field_validator("reason", mode="before")
    @classmethod
    def _r(cls, x): return v.optional_text(x, "Reason", max=300)


class ReviewIn(Body):
    rating: Any = None
    comment: Any = None

    @field_validator("rating", mode="before")
    @classmethod
    def _r(cls, x): return v.integer(x, "Rating", min=1, max=5)

    @field_validator("comment", mode="before")
    @classmethod
    def _c(cls, x): return v.optional_text(x, "Comment", max=1000)


class ReplyIn(Body):
    reply: Any = None

    @field_validator("reply", mode="before")
    @classmethod
    def _r(cls, x): return v.text(x, "Reply", min=2, max=500)


class MarkReadIn(Body):
    ids: Any = None

    @field_validator("ids", mode="before")
    @classmethod
    def _i(cls, x):
        if x is None:
            return None  # None = mark everything read
        if not isinstance(x, list) or len(x) > 200:
            raise ValueError("ids must be a list of notification ids")
        return [v.integer(i, "Notification id", min=1, max=2147483647) for i in x]



# ---------------------------------------------------------------- marketplace extensions

MAX_QUOTE_PHOTO_BYTES = 1_200_000
ALLOWED_PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}


class QuotePhotoIn(Body):
    filename: Any = None
    contentType: Any = None
    dataBase64: Any = None

    @field_validator("filename", mode="before")
    @classmethod
    def _filename(cls, x):
        value = v.text(x, "Photo filename", min=1, max=100)
        # Never retain directory paths supplied by a browser/client.
        value = value.replace("\\", "/").split("/")[-1]
        return re.sub(r"[^A-Za-z0-9._ -]", "_", value) or "repair-photo"

    @field_validator("contentType", mode="before")
    @classmethod
    def _content_type(cls, x):
        value = v.one_of(x, "Photo type", tuple(ALLOWED_PHOTO_TYPES))
        return value

    @field_validator("dataBase64", mode="before")
    @classmethod
    def _data(cls, x):
        value = v.text(x, "Photo data", min=20, max=MAX_QUOTE_PHOTO_BYTES * 2)
        try:
            raw = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("Photo data is not valid base64") from None
        if not raw or len(raw) > MAX_QUOTE_PHOTO_BYTES:
            raise ValueError("Each photo must be smaller than 1.2 MB")
        signatures = {
            "image/jpeg": raw.startswith(b"\xff\xd8\xff"),
            "image/png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
            "image/webp": len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP",
        }
        # Content type is checked against the actual file signature, not only the browser MIME label.
        if not any(signatures.values()):
            raise ValueError("Photo must be a valid JPEG, PNG or WebP image")
        return value

    @property
    def size_bytes(self):
        return len(base64.b64decode(self.dataBase64))


class QuoteRequestIn(Body):
    categorySlug: Any = None
    title: Any = None
    description: Any = None
    address: Any = None
    city: Any = None
    lat: Any = None
    lng: Any = None
    photos: Any = None

    @field_validator("categorySlug", mode="before")
    @classmethod
    def _category(cls, x): return v.text(x, "Service category", min=2, max=40)

    @field_validator("title", mode="before")
    @classmethod
    def _title(cls, x): return v.text(x, "Job title", min=5, max=120)

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, x): return v.text(x, "Job description", min=20, max=2000)

    @field_validator("address", mode="before")
    @classmethod
    def _address(cls, x): return v.text(x, "Service address", min=5, max=255)

    @field_validator("city", mode="before")
    @classmethod
    def _city(cls, x): return v.text(x, "City or locality", min=2, max=80)

    @field_validator("lat", mode="before")
    @classmethod
    def _lat(cls, x): return v.number(x, "Latitude", min=-90, max=90, required=False)

    @field_validator("lng", mode="before")
    @classmethod
    def _lng(cls, x): return v.number(x, "Longitude", min=-180, max=180, required=False)

    @field_validator("photos", mode="before")
    @classmethod
    def _photos(cls, x):
        if x in (None, ""):
            return []
        if not isinstance(x, list) or len(x) > 3:
            raise ValueError("Add up to three photos")
        photos = []
        for photo in x:
            try:
                photos.append(QuotePhotoIn.model_validate(photo))
            except ValidationError as e:
                raise ValueError(str(e.errors()[0]["msg"]).removeprefix("Value error, ")) from None
        if sum(photo.size_bytes for photo in photos) > 3_000_000:
            raise ValueError("The combined photo size must be below 3 MB")
        return photos

    @model_validator(mode="after")
    def _coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both latitude and longitude, or leave both blank")
        return self


class QuoteOfferIn(Body):
    amount: Any = None
    message: Any = None
    estimatedDays: Any = None

    @field_validator("amount", mode="before")
    @classmethod
    def _amount(cls, x): return v.number(x, "Quote amount", min=100, max=500000, decimals=2)

    @field_validator("message", mode="before")
    @classmethod
    def _message(cls, x): return v.text(x, "Quote message", min=10, max=1200)

    @field_validator("estimatedDays", mode="before")
    @classmethod
    def _days(cls, x): return v.integer(x, "Estimated days", min=1, max=365, required=False, default=1)


class TrackingUpdateIn(Body):
    stage: Any = None
    note: Any = None
    shareLocation: Any = None
    lat: Any = None
    lng: Any = None

    @field_validator("stage", mode="before")
    @classmethod
    def _stage(cls, x): return v.one_of(x, "Job stage", ("on_the_way", "arrived"), required=False)

    @field_validator("note", mode="before")
    @classmethod
    def _note(cls, x): return v.optional_text(x, "Update note", max=300)

    @field_validator("shareLocation", mode="before")
    @classmethod
    def _share(cls, x): return None if x is None else v.boolean(x, "Share location", default=False)

    @field_validator("lat", mode="before")
    @classmethod
    def _lat(cls, x): return v.number(x, "Latitude", min=-90, max=90, required=False)

    @field_validator("lng", mode="before")
    @classmethod
    def _lng(cls, x): return v.number(x, "Longitude", min=-180, max=180, required=False)

    @model_validator(mode="after")
    def _shape(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both latitude and longitude, or neither")
        if self.shareLocation is True and self.lat is None:
            raise ValueError("Location sharing requires a current GPS position")
        if self.stage is None and self.shareLocation is None and self.lat is None and self.note is None:
            raise ValueError("Provide a job stage or a location-sharing update")
        return self


class ProviderVerificationIn(Body):
    identityDocumentType: Any = None
    identityName: Any = None
    certificateTitle: Any = None
    certificateIssuer: Any = None
    experienceYears: Any = None
    portfolioUrl: Any = None

    @field_validator("identityDocumentType", mode="before")
    @classmethod
    def _doc_type(cls, x): return v.one_of(x, "Identity document type", ("aadhaar", "passport", "driving_licence", "voter_id", "business_registration"))

    @field_validator("identityName", mode="before")
    @classmethod
    def _identity_name(cls, x): return v.text(x, "Name as shown on identity document", min=2, max=100)

    @field_validator("certificateTitle", mode="before")
    @classmethod
    def _certificate(cls, x): return v.optional_text(x, "Certificate or trade qualification", max=120)

    @field_validator("certificateIssuer", mode="before")
    @classmethod
    def _issuer(cls, x): return v.optional_text(x, "Issuing organisation", max=120)

    @field_validator("experienceYears", mode="before")
    @classmethod
    def _experience(cls, x): return v.integer(x, "Experience years", min=0, max=60, required=False, default=0)

    @field_validator("portfolioUrl", mode="before")
    @classmethod
    def _portfolio(cls, x):
        value = v.optional_text(x, "Portfolio URL", max=500)
        if value:
            parsed = urlparse(value)
            if parsed.scheme != "https" or not parsed.netloc:
                raise ValueError("Portfolio URL must use HTTPS")
        return value


class VerificationReviewIn(Body):
    status: Any = None
    reviewNote: Any = None

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, x): return v.one_of(x, "Review status", ("verified", "rejected"))

    @field_validator("reviewNote", mode="before")
    @classmethod
    def _review_note(cls, x): return v.optional_text(x, "Review note", max=500)


# ---------------------------------------------------------------- new operational workflows

class SavedAddressIn(Body):
    label: Any = None
    address: Any = None
    city: Any = None
    postalCode: Any = None
    landmark: Any = None
    lat: Any = None
    lng: Any = None
    isDefault: Any = False

    @field_validator("label", mode="before")
    @classmethod
    def _label(cls, x): return v.text(x, "Address label", min=2, max=40)

    @field_validator("address", mode="before")
    @classmethod
    def _address(cls, x): return v.text(x, "Address", min=5, max=255)

    @field_validator("city", mode="before")
    @classmethod
    def _city(cls, x): return v.text(x, "City or locality", min=2, max=100)

    @field_validator("postalCode", mode="before")
    @classmethod
    def _postal(cls, x): return v.optional_text(x, "PIN code", max=12)

    @field_validator("landmark", mode="before")
    @classmethod
    def _landmark(cls, x): return v.optional_text(x, "Landmark", max=120)

    @field_validator("lat", mode="before")
    @classmethod
    def _lat(cls, x): return v.number(x, "Latitude", min=-90, max=90, required=False)

    @field_validator("lng", mode="before")
    @classmethod
    def _lng(cls, x): return v.number(x, "Longitude", min=-180, max=180, required=False)

    @field_validator("isDefault", mode="before")
    @classmethod
    def _default(cls, x): return v.boolean(x, "Default address", default=False)

    @model_validator(mode="after")
    def _coordinates(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both latitude and longitude, or neither")
        return self


class MessageIn(Body):
    body: Any = None

    @field_validator("body", mode="before")
    @classmethod
    def _body(cls, x): return v.text(x, "Message", min=1, max=2000)


class PaymentVerifyIn(Body):
    orderId: Any = None
    paymentId: Any = None
    signature: Any = None

    @field_validator("orderId", mode="before")
    @classmethod
    def _order(cls, x): return v.text(x, "Gateway order id", min=5, max=80)

    @field_validator("paymentId", mode="before")
    @classmethod
    def _payment(cls, x): return v.text(x, "Gateway payment id", min=5, max=80)

    @field_validator("signature", mode="before")
    @classmethod
    def _signature(cls, x): return v.text(x, "Payment signature", min=32, max=256)


# ---------------------------------------------------------------- operations 3.1: disputes, refunds, payouts and admin actions

class DisputeIn(Body):
    reason: Any = None
    description: Any = None

    @field_validator("reason", mode="before")
    @classmethod
    def _reason(cls, x): return v.one_of(x, "Dispute reason", ("service_quality", "damage", "no_show", "billing", "safety", "professional_conduct", "other"))

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, x): return v.text(x, "Description", min=20, max=2000)


class RefundRequestIn(Body):
    amountMinor: Any = None
    reason: Any = None

    @field_validator("amountMinor", mode="before")
    @classmethod
    def _amount(cls, x): return v.integer(x, "Refund amount (paise)", min=1, max=100000000)

    @field_validator("reason", mode="before")
    @classmethod
    def _reason(cls, x): return v.text(x, "Refund reason", min=8, max=500)


class AdminDisputeUpdateIn(Body):
    status: Any = None
    resolutionNote: Any = None

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, x): return v.one_of(x, "Dispute status", ("under_review", "resolved_customer", "resolved_provider", "closed"))

    @field_validator("resolutionNote", mode="before")
    @classmethod
    def _note(cls, x): return v.optional_text(x, "Resolution note", max=1000)

    @model_validator(mode="after")
    def _resolution_required(self):
        if self.status in ("resolved_customer", "resolved_provider", "closed") and not (self.resolutionNote or "").strip():
            raise ValueError("A resolution note is required when closing a dispute")
        return self


class AdminRefundActionIn(Body):
    action: Any = None
    note: Any = None
    externalReference: Any = None

    @field_validator("action", mode="before")
    @classmethod
    def _action(cls, x): return v.one_of(x, "Refund action", ("approve", "reject", "record_external"))

    @field_validator("note", mode="before")
    @classmethod
    def _note(cls, x): return v.optional_text(x, "Admin note", max=1000)

    @field_validator("externalReference", mode="before")
    @classmethod
    def _reference(cls, x): return v.optional_text(x, "External refund reference", max=120)

    @model_validator(mode="after")
    def _external_reference(self):
        if self.action == "record_external" and not self.externalReference:
            raise ValueError("An external refund reference is required")
        return self


class AdminPayoutActionIn(Body):
    action: Any = None
    note: Any = None
    transferReference: Any = None

    @field_validator("action", mode="before")
    @classmethod
    def _action(cls, x): return v.one_of(x, "Payout action", ("approve", "mark_paid", "hold", "release", "mark_failed", "retry"))

    @field_validator("note", mode="before")
    @classmethod
    def _note(cls, x): return v.optional_text(x, "Admin note", max=1000)

    @field_validator("transferReference", mode="before")
    @classmethod
    def _reference(cls, x): return v.optional_text(x, "Transfer reference", max=120)

    @model_validator(mode="after")
    def _reference_required(self):
        if self.action == "mark_paid" and not self.transferReference:
            raise ValueError("A bank or payout provider reference is required")
        return self


class AdminUserStatusIn(Body):
    status: Any = None
    reason: Any = None

    @field_validator("status", mode="before")
    @classmethod
    def _status(cls, x): return v.one_of(x, "Account status", ("active", "suspended"))

    @field_validator("reason", mode="before")
    @classmethod
    def _reason(cls, x): return v.optional_text(x, "Suspension reason", max=500)

    @model_validator(mode="after")
    def _suspension_reason(self):
        if self.status == "suspended" and not self.reason:
            raise ValueError("A reason is required when suspending an account")
        return self


class AdminBookingCancelIn(Body):
    reason: Any = None

    @field_validator("reason", mode="before")
    @classmethod
    def _reason(cls, x): return v.text(x, "Cancellation reason", min=8, max=300)


# ---------------------------------------------------------------- query strings (parsed by hand for clear messages)

def _wrap(fn):
    try:
        return fn()
    except ValueError as e:
        raise unprocessable(str(e), [{"field": "", "message": str(e)}]) from None


def parse_search(q: dict) -> dict:
    def run():
        lat = v.number(q.get("lat"), "lat", min=-90, max=90, required=False)
        lng = v.number(q.get("lng"), "lng", min=-180, max=180, required=False)
        if (lat is None) != (lng is None):
            raise ValueError("Provide both lat and lng, or neither")
        return {
            "category": v.optional_text(q.get("category"), "Category", max=40),
            "city": v.optional_text(q.get("city"), "City or locality", max=80),
            "q": v.optional_text(q.get("q"), "Search text", max=60),
            "lat": lat, "lng": lng,
            "radius_km": v.number(q.get("radiusKm"), "radiusKm", min=1, max=200, required=False, default=25),
            "min_rating": v.number(q.get("minRating"), "minRating", min=0, max=5, required=False),
            "max_rate": v.number(q.get("maxRate"), "maxRate", min=0, max=1000000, required=False, decimals=2),
            "sort": v.one_of(q.get("sort"), "sort", SORTS, required=False),
            "favourites_only": str(q.get("favourites", "")).lower() in ("1", "true", "yes"),
            "limit": v.integer(q.get("limit"), "limit", min=1, max=100, required=False, default=50),
            "offset": v.integer(q.get("offset"), "offset", min=0, max=100000, required=False, default=0),
        }
    return _wrap(run)


def parse_slots(q: dict) -> dict:
    return _wrap(lambda: {
        "date": v.iso_date(q.get("date"), "date"),
        "duration": v.integer(q.get("duration"), "duration", min=1, max=MAX_DURATION, required=False, default=1),
    })


def parse_calendar(q: dict) -> dict:
    return _wrap(lambda: {"days": v.integer(q.get("days"), "days", min=1, max=60, required=False, default=14),
                          "duration": v.integer(q.get("duration"), "duration", min=1, max=MAX_DURATION, required=False, default=1)})


def parse_booking_list(q: dict) -> dict:
    return _wrap(lambda: {
        "status": v.one_of(q.get("status"), "status", ("pending", "confirmed", "completed", "cancelled", "rejected", "expired", "upcoming", "past"), required=False),
        "limit": v.integer(q.get("limit"), "limit", min=1, max=200, required=False, default=100),
    })
