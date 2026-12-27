# FixItNow architecture

React SPA → FastAPI JSON API → SQLite (default) or PostgreSQL. In production one container serves both: FastAPI answers `/api/*` and serves the built React app for every other path.

```mermaid
flowchart TB
  R[React SPA] --> A[FastAPI app: errors, CSP, rate limit]
  A --> D[Dependencies: db, now, current user, role guards]
  D --> RT[routes.py: thin handlers]
  RT --> SC[schemas.py: validation with friendly messages]
  RT --> SV[services/: SQL + ownership checks]
  SV --> DM[domain/: pure rules]
  SV --> DB[(SQLite / PostgreSQL)]
```

## Layers
| Layer | Folder | Job |
|---|---|---|
| Routes | `backend/app/routes.py` | HTTP only: validate, call a service, return a dict |
| Schemas | `app/schemas.py`, `app/validation.py` | pydantic v2 request models; every message is written for people |
| Services | `app/services/` | Use cases. Raw SQL with `?` placeholders (`app/db.py` adapts them for SQLite or PostgreSQL). All authorisation lives here. |
| Domain | `app/domain/` | Framework-free and database-free: `clock` (business time), `slots`, `flow` (state machine and cancellation rules), `pricing`, `geo`. Unit-tested without any setup. |
| Infrastructure | `config.py`, `db.py`, `security.py` (scrypt, JWT), `ratelimit.py`, `deps.py`, `main.py` | |

## Data model
```mermaid
erDiagram
  users ||--o| provider_profiles : "provider has one"
  categories ||--o{ provider_profiles : classifies
  provider_profiles ||--o{ availability : "weekly window"
  provider_profiles ||--o{ time_off : "days off"
  provider_profiles ||--o{ bookings : receives
  users ||--o{ bookings : "customer makes"
  bookings ||--o{ booking_slots : "holds hours"
  bookings ||--o| reviews : "reviewed once"
  users ||--o{ favourites : saves
  users ||--o{ notifications : receives
```

## Key design decisions
1. **No double booking, enforced by the database.** `booking_slots` has one row per provider-hour held by a live booking, with `PRIMARY KEY (provider_id, date, hour)`. A multi-hour job inserts several rows, so overlapping bookings of any length collide on the key even when two requests race; the loser gets `409`. The code also checks first, to give a precise reason (outside hours, day off, taken). Cancelling, rejecting or expiring deletes the rows and reopens the time. (`test_simultaneous_bookings…` races six threads at one slot on a real SQLite file and asserts exactly one winner.)
2. **Booking state machine** in `domain/flow.py`: one table lists each action, who may do it and from which state, plus the timing rules (no confirming after the start, no completing before it, customers cancel confirmed jobs only until the cut-off). Pure, so it is tested exhaustively.
3. **Compare-and-set transitions.** `UPDATE … WHERE id = ? AND status = <the status we validated>`; zero rows changed means someone else acted first → `409`.
4. **Roles are relative to the booking.** A provider acts only on bookings for their own profile and a customer only on their own; anyone else gets the same `404` as a missing booking (nothing leaks).
5. **Money is integer paise.** The hourly rate is copied into the booking, so price changes never alter existing jobs. GST uses integer half-up rounding (not Python's banker's rounding); profile rates are converted with `Decimal`, so 19.99 is exactly 1999.
6. **Business time zone.** `domain/clock.py` evaluates "today" and "the current hour" in `APP_TIMEZONE`. The client reads `/api/meta` so it agrees. Dates are validated as real calendar days and bookings are limited to 60 days ahead.
7. **Lazy expiry.** A pending request nobody answered before its start time becomes `expired` (and its hours are released) the next time bookings are listed or touched. No background worker needed. The write happens in a GET; it is idempotent.
8. **Hours changes are conflict-checked.** Shrinking working hours, or adding a day off, is refused when it would strand an existing pending/confirmed booking.
9. **Search without N+1.** One SQL query joins rating and job-count aggregates; a bounding box narrows rows in SQL, exact haversine distance and the provider's own service radius are applied in Python. Fine for thousands of providers (see Scaling).
10. **Privacy.** Phone numbers appear only for `confirmed`/`completed` bookings; reviews show "Asha M.", not full names; password hashes never leave the service layer; changing a password invalidates old tokens (a hash fingerprint is embedded in the JWT).
11. **Portable SQL.** One `schema.sql` for both databases (`{pk}`/`{ts}` placeholders). `?` placeholders, `INSERT … RETURNING id`, no dialect-specific functions.
12. **Error envelope.** Every failure is `{"error": {"code", "message", "details"?}}`, including 404s for unknown API routes, malformed JSON and unexpected 500s (logged, never leaked).

## Frontend structure
| Folder | Job |
|---|---|
| `src/lib` | `api.js` (fetch wrapper, 401 event, `ApiError`), `format.js` (money, dates, hours), `listing.js` (List your service rules), `howItWorks.js` (instruction text) |
| `src/context` | `auth`, `toast`, `meta` (server rules and business "today") |
| `src/hooks` | `useGet` (abortable fetch with reload), `useAction` (double-click-safe), `useDebounce`, `useTheme`, `useTitle` |
| `src/components` | Navbar (notification bell), ProviderCard, MapView (Leaflet), FavouriteButton, ConfirmDialog (focus trap), Stars, Skeleton, States, ErrorBoundary |
| `src/pages` | Home, HowItWorks, OfferService, ProviderPage, Bookings, Quotes, Tracking, Messages, Addresses, Disputes, RefundHistory, ProviderProfile, Earnings, Favourites, Invoice, Account, Login, Register, AdminDashboard, VerificationReview, NotFound |

Home is in the first download and other pages load on demand. `styles.css` holds the base styles and `theme.css` the visual layer on top. Search filters live in the URL; every fetch in an effect is cancellable so late answers never overwrite newer ones; pages show skeletons, empty states and error states with retry; light/dark follow the OS until the person chooses; the invoice has print styles.

## Scaling ideas
- PostGIS (`ST_DWithin`) instead of the bounding box.
- Cache `/categories` and popular searches; denormalise average rating.
- Replace polling for notifications with server-sent events; send email/SMS from a queue.
- Real payments with webhooks and idempotency keys on booking creation.
- A shared rate limiter (Redis) when running more than one process.
