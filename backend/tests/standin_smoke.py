"""Route-wiring smoke test that runs WITHOUT fastapi installed: a throwaway stand-in for the fastapi module records the
routes, then the real handlers are called directly. Run by tests/test_routes_standin.py (skipped when real fastapi exists)."""
import inspect
import re
import sys
import types
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

fa = types.ModuleType("fastapi")


class APIRouter:
    def __init__(self, prefix="", **k):
        self.prefix, self.routes = prefix, []

    def _method(self, method):
        def deco(path, **kw):
            def wrap(fn):
                self.routes.append((method, self.prefix + path, fn, kw))
                return fn
            return wrap
        return deco

    def __getattr__(self, name):
        if name in ("get", "post", "put", "patch", "delete"):
            return self._method(name)
        raise AttributeError(name)


class Request:
    def __init__(self, query=None):
        self.query_params = query or {}


class Response:
    def __init__(self, status_code=200):
        self.status_code = status_code


fa.APIRouter, fa.Depends, fa.Path, fa.Header = APIRouter, (lambda f=None: f), (lambda **k: None), (lambda **k: None)
fa.Request, fa.Response = Request, Response
sys.modules["fastapi"] = fa

from app import routes, schemas  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import Database  # noqa: E402
from app.domain.clock import Now  # noqa: E402
from app.errors import AppError  # noqa: E402
from app.services.catalog import ensure_categories  # noqa: E402

TODAY = date(2026, 10, 14)
NOW = Now(TODAY, 10)
FRI = TODAY + timedelta(days=2)
S = Settings(jwt_secret="x" * 40)
db = Database("sqlite:///:memory:")
db.create_schema()
with db.session() as c:
    ensure_categories(c)

# ---- wiring: every path parameter has a matching handler argument, and "me" routes come before /providers/{id}
paths = [(m, p) for m, p, _, _ in routes.router.routes]
assert len(paths) == len(set(paths)), "duplicate route"
for method, path, fn, kw in routes.router.routes:
    for name in re.findall(r"{(\w+)}", path):
        assert name in inspect.signature(fn).parameters, f"{method} {path}: handler {fn.__name__} lacks '{name}'"
order = [p for m, p in paths if m == "get"]
assert order.index("/api/providers/me") < order.index("/api/providers/{provider_id}")
assert order.index("/api/providers/me/earnings") < order.index("/api/providers/{provider_id}")
print("routes registered:", len(paths))

# ---- flow through the real handlers
reg = routes.register(schemas.RegisterIn(name="Ravi Kumar", email="r@x.co", password="Passw0rd!x", role="provider", phone="9876543210"), db, S)
prov = reg["user"]
cust = routes.register(schemas.RegisterIn(name="Asha Rao", email="a@x.co", password="Passw0rd!x"), db, S)["user"]
profile = schemas.ProfileIn(categorySlug="plumber", headline="Expert plumber", hourlyRate=500, city="Delhi", lat=28.6, lng=77.2,
                            availability=[{"weekday": d, "startHour": 9, "endHour": 17} for d in range(1, 6)])
pid = routes.save_my_profile(profile, prov, db, NOW)["profile"]["id"]
assert routes.my_profile(prov, db)["profile"]["id"] == pid
found = routes.search_providers(Request({"category": "plumber", "lat": "28.6", "lng": "77.2"}), cust, db)
assert found["total"] == 1 and found["providers"][0]["hourlyRateMinor"] == 50000
assert len(routes.provider_slots(pid, Request({"date": FRI.isoformat()}), db, NOW)["slots"]) == 8
assert routes.provider_calendar(pid, Request({"days": "7"}), db, NOW)["days"][0]["date"] == TODAY.isoformat()
b = routes.create_booking(schemas.BookingIn(providerId=pid, date=FRI.isoformat(), startHour=10, address="12 MG Road"), cust, db, NOW, S)["booking"]
try:
    routes.create_booking(schemas.BookingIn(providerId=pid, date=FRI.isoformat(), startHour=10, address="12 MG Road"), cust, db, NOW, S)
    raise SystemExit("double booking accepted")
except AppError as e:
    assert e.status == 409
assert routes.list_bookings(Request({"status": "upcoming"}), prov, db, NOW, S)["bookings"][0]["id"] == b["id"]
assert routes.my_notifications(prov, db)["unread"] == 1
routes.booking_action(b["id"], schemas.ActionIn(action="confirm"), prov, db, NOW, S)
done = routes.booking_action(b["id"], schemas.ActionIn(action="complete", hoursWorked=2), prov, db, Now(FRI, 11), S)["booking"]
assert done["status"] == "completed"
assert routes.booking_invoice(b["id"], cust, db, Now(FRI, 11))["invoice"]["totalMinor"] == 118000
routes.review_booking(b["id"], schemas.ReviewIn(rating=5, comment="Great"), cust, db)
routes.reply_to_review(b["id"], schemas.ReplyIn(reply="Thank you"), prov, db)
assert routes.provider_detail(pid, cust, db)["reviews"][0]["reply"] == "Thank you"
assert routes.add_favourite(pid, cust, db) == {"favourite": True} and len(routes.my_favourites(cust, db)["providers"]) == 1
assert routes.my_earnings(prov, db, NOW)["totals"]["totalMinor"] == 118000
off = routes.add_time_off(schemas.TimeOffIn(date=(TODAY + timedelta(days=9)).isoformat()), prov, db, NOW)["timeOff"]
assert routes.remove_time_off(off["id"], prov, db).status_code == 204
assert routes.read_notifications(schemas.MarkReadIn(ids=None), cust, db)["unread"] == 0
assert routes.update_me(schemas.UpdateMeIn(name="Asha R"), cust, db)["user"]["name"] == "Asha R"
assert routes.change_password(schemas.PasswordIn(currentPassword="Passw0rd!x", newPassword="Another1234"), cust, db, S)["ok"]
assert routes.health(db) == {"status": "ok"}
m = routes.meta(S, NOW)
assert m["today"] == "2026-10-14" and m["maxAdvanceDays"] == 60 and m["gstPercent"] == 18
print("standin smoke OK")
