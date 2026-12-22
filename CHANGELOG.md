# Changelog

## 2.5.0 - Marketplace and mobile experience refresh

### Experience and interface
- Rebuilt the discovery homepage around the provided futuristic marketplace direction: service search, real category/result counters, provider cards and an interactive map in one responsive dashboard.
- Removed placeholder editorial counters and labels; all displayed counts now come from the live category and provider API responses.
- Added a mobile-first Map / Professionals switch, safe-area-aware bottom navigation, compact filters and responsive service/booking sections.
- Connected map marker selection to the corresponding provider result and added provider category, price and profile details to map popups.

### Map and search reliability
- Changed the default basemap from the unauthenticated CARTO endpoint that returned API-key watermark tiles to standard OpenStreetMap tiles, with Esri as a fallback.
- Preserved visible map attribution and changed the cross-origin referrer policy to the origin-only `strict-origin-when-cross-origin` setting.
- Added the provider-search `mappedTotal` field without changing existing result fields or booking behaviour; radius filtering uses the existing `radiusKm` API input.
- Map markers use only stored, valid provider coordinates. They represent provider-published service locations, not live GPS tracking.

### Compatibility
- No database schema migration is required. Existing bookings, accounts, favourites and provider profiles are retained.

---

## 2.0.0 - Port to FastAPI + React, new features, more fixes

### Ported
Express + Knex + PostgreSQL became **FastAPI** with a portable raw-SQL layer (SQLite by default, PostgreSQL via `DATABASE_URL`), pydantic v2 request models with friendly messages, PyJWT, stdlib scrypt password hashing, an in-process rate limiter and a uniform `{"error": {"code", "message", "details"?}}` envelope. Business rules moved into a framework-free `domain/` package. The React client was redesigned (new visual identity, light/dark, accessible dialogs, skeleton/empty/error states) and uses `fetch` instead of axios. One Docker image builds the client and serves it from FastAPI.

### New features
- Multi-hour bookings (1-8 h) with overlap-proof slots; calendar showing free slots per day
- Days off for providers; conflict checks when changing hours or adding a day off
- Cancellation rules: customers cancel confirmed jobs until a cut-off, providers until the start, with an optional reason; unanswered requests expire and free their hours
- Favourites, in-app notifications with unread bell, review replies
- Provider earnings dashboard (monthly chart, GST, upcoming)
- Sorting by rating, price (both ways), experience and jobs done; pagination; printable invoice
- `GET /api/meta` so the client and server agree on "today" and booking limits

### Bugs found and fixed while porting
| # | Problem in 1.1.0 | Fix |
|---|---|---|
| 1 | Providers could invoice up to 12 hours for a 1-hour slot, overlapping their next booking | Bookings carry a duration; every hour is held; hours worked default to the booked duration |
| 2 | Minimum-rating filter compared the *rounded* rating (4.46 passed "4.5+") | Compared on the real average |
| 3 | Phone validation accepted `-------` | 7-15 digits required |
| 4 | Providers could shrink their hours (or leave) under customers who had already booked | Hours changes are conflict-checked |
| 5 | A customer could cancel a confirmed job minutes before the start; anyone could "cancel" after it began | Cancellation windows and start-time rules |
| 6 | Pending requests nobody answered stayed pending forever, blocking the slot | Lazy expiry releases the hours |
| 7 | A password change did not sign out existing sessions | Tokens carry a password-hash fingerprint |
| 8 | bcrypt silently ignores everything after 72 bytes of a password | scrypt over the full password |
| 9 | Review names exposed customers' full names | "Asha M." |
| 10 | GST rounding relied on floating point (`Math.round` on floats) | Integer half-up rounding; money is integer paise on the wire |
| 11 | Search matched `%` and `_` as wildcards | Escaped, literal matching |
| 12 | Search computed distance for every active provider | SQL bounding box first |
| 13 | A customer could hold overlapping bookings with two providers | Rejected with a clear message |

### Notes
Money fields are now integer paise (`hourlyRateMinor`, `subtotalMinor`…). Validation errors are `422` (was `400`). See [docs/API.md](docs/API.md).

---

## 1.1.0 - Full audit, bug fixes and redesign

### 🐞 Bugs found and fixed

**Would stop the project from working**
| # | Problem | Fix |
|---|---|---|
| 1 | `middleware/error.js` imported `multer`, which is not in `package.json` → the API crashed on startup (`ERR_MODULE_NOT_FOUND`) | Removed the leftover import; body-parser errors (malformed JSON, too large) are now handled by status |
| 2 | `npm test` used `NODE_ENV=test …` inline (fails on Windows) and a quoted glob that Node 20 cannot expand | `scripts/test.js` runner: works on every OS and Node ≥ 20 |
| 3 | CI used `cache-dependency-path` pointing at lock files that were not in the repo → CI failed immediately | CI installs with `npm ci` when a lock file exists, `npm install` otherwise |
| 4 | Docker: everyone shared one rate-limit bucket (nginx did not forward client IPs), so ~50 logins per 15 min locked out the whole site | nginx sends `X-Forwarded-For`; the API sets `trust proxy`; limits apply per client and only count failures |
| 5 | Dockerfile, compose and `.gitignore` carried upload/volume leftovers from another project; unused `platformFeePercent` config | Removed |

**Wrong behaviour**
| # | Problem | Fix |
|---|---|---|
| 6 | A customer could book an hour **earlier today** (only the date was checked) | Slots and bookings are evaluated in the business time zone; started hours are hidden and rejected |
| 7 | "Today" used UTC, so between 00:00 and 05:30 IST the app showed yesterday | `APP_TIMEZONE` (default `Asia/Kolkata`) on the server, same on the client |
| 8 | Impossible dates such as `2026-02-31` passed the regex and caused a **500** in PostgreSQL | Real calendar-date validation; 60-day booking horizon |
| 9 | `/providers/abc`, `/bookings/abc/status` → **500** | Ids are validated; malformed ids return `404` |
| 10 | A provider could mark a future job complete (and so create an invoice for work not yet done) | Completion is allowed only after the start time; API exposes `canComplete` |
| 11 | Race: customer cancels while provider confirms → last write silently wins | Compare-and-set update; the loser gets `409` |
| 12 | Double-click on "Submit review" or "Sign up" → unique violation → **500** | Mapped to `409` with a clear message |
| 13 | Providers could register without a phone, yet customers need it after confirmation | Phone required for providers (API + UI) |
| 14 | Login timing revealed which emails exist; JWT verify did not pin the algorithm | Dummy hash comparison; `algorithms: ["HS256"]` |
| 15 | A placeholder `JWT_SECRET` copied from `.env.example` was accepted in production | Production refuses placeholder / short secrets |
| 16 | Home: stale error stayed on screen, out-of-order responses overwrote newer results, map re-fit (and reset the user's zoom) on every render | Errors reset per search, `AbortController`, map re-fits only when results change |
| 17 | Provider page: one shared error for slots and booking, no cancellation, empty date input broke the request | Separate states, cancellable requests, guarded date picker |
| 18 | Profile page: unhandled promise rejections, cryptic server messages for end ≤ start | Error handling + friendly client-side validation |
| 19 | A network blip on page load logged the user out | Only a 401 clears the session; expiry uses an event, not a hard reload |
| 20 | UI promised "verified" pros, but there is no verification | Copy corrected |

### ✨ New features
- Free-text search, max-price filter, filters stored in the URL, List/Map toggle on phones, hover-synced price-tag map markers
- 14-day date strip, booking summary with GST estimate, remembered address
- Rating histogram, experience, jobs-completed on provider pages and cards (`experience_years` migration)
- Booking progress tracker, tabs, personal/provider dashboards (spent / earned), auto-refresh, hours stepper, confirm dialogs
- Account page (name, phone, password), `PATCH /auth/me`, `POST /auth/change-password`
- Provider profile preview, working-hour presets, validation
- Dark mode switch, toasts, skeleton loaders, error boundary, 404 page, skip-link, mobile menu, per-page titles
- Seed: 21 providers in 7 cities with reviews and bookings; optional `SEED_DEMO=true` on boot
- nginx: gzip, long-lived caching for hashed assets, security headers

### 🧪 Tests
Added tests for: time-zone clock, real-date validation, hours already started, malformed ids, impossible dates, 60-day horizon, completing before start, free-text/price search, rating breakdown, account updates, password change, provider phone requirement.

## Marketplace polish patch
- Fixed native city dropdown option contrast in dark mode while retaining the light hero control.
- Replaced the dark CARTO tile endpoint with a light CARTO basemap and an OpenStreetMap fallback when tile requests fail.
- Added a visible map-tile failure notice so a blank/grey map is not presented without explanation.
- Set the Compose host-port default to 8001 to avoid the port 8000 conflict observed alongside other local projects. `APP_PORT` in `.env` can still override it.
- No database schema or existing booking/authentication logic was changed in this patch.

## Map reliability and theme contrast follow-up
- Removed the automatic fallback to the OpenStreetMap standard tile endpoint; it was the source of the visible 403 blocked-tile panels in the supplied screenshot.
- Configured an Esri World Street Map tile endpoint as the default and added build-time `VITE_MAP_TILE_URL` / `VITE_MAP_ATTRIBUTION` overrides for deployments using another licensed provider.
- Map tile failures are counted instead of switching providers after a single failed tile; repeated failures show an explicit, accessible status message while provider markers and the list remain available.
- Hardened map marker coordinate checks and made provider category labels safe when category metadata is absent.
- Forced the homepage city selector and its native options to use a high-contrast light popup in dark mode on Chromium/Windows.
- Updated `.env.example` to use port 8001 and documented optional map-provider overrides. Existing `.env` files and database volumes are not modified by the package.
- Added unit tests for default map configuration, deployment overrides and empty configuration values.

## 2.5.5 — Quotes, Tracking & Verification

- Added repair quote requests with up to three validated photos and provider estimates.
- Removed photo EXIF/GPS metadata in the browser before upload; enforced file signature and size checks in the API.
- Protected customer address and exact coordinates until their quote is accepted; limited provider access to the accepted request.
- Added booking progress milestones and booking-scoped opt-in GPS sharing with automatic completion cleanup and stale-point expiry.
- Added reviewer-controlled professional verification; public verified badges require the reviewer secret and explicit approval.
- Added backend and frontend workflow tests and setup documentation.

## 3.0.0 — Marketplace workflow foundation

- Added private booking-linked customer/professional text conversations with participant authorization and unread state.
- Added customer saved-address CRUD and default selection, now reused in direct booking and photo quote-request forms.
- Added optional Razorpay server-side order creation, signature verification and signed/idempotent webhook status updates. Checkout remains disabled until all server-side keys, including the webhook secret, are configured.
- Added a separate token-protected read-only operations dashboard with live database aggregates, recent bookings and audit events.
- Added audit history for professional verification review decisions.
- Added a PWA manifest, app icon, offline fallback and static-only service worker which never caches API/private responses.
- Added webhook request size protection, payment CSP support and API/setup documentation.
- Preserved the existing authentication, provider discovery, booking, quote, tracking, earnings, review, favourite, notification and verification foundations.
- Explicit release boundaries are documented in `FIXITNOW-3.0-IMPLEMENTATION-STATUS.md`.

## 3.1.0 — Operational completion

- Expanded the protected admin workspace for account controls, booking cancellation, disputes, refunds, provider payout ledger actions and operational audit history.
- Added status filtering for admin booking, dispute, refund and payout lists and regression tests for the UI query mapping and backend filters.
- Added customer dispute/refund entry points and support/refund history pages.
- Added provider payout ledger visibility, held/eligible/approved/paid/failed status summaries and reconciliation actions.
- Added payout retry protection and signed Razorpay refund webhook coverage.
- Added Playwright Chromium smoke tests and optional authenticated customer, professional and admin workspace tests.
- Added an isolated GitHub Actions E2E stack with CI-only credentials and seeded demo accounts.
- Documented financial settlement limitations and production operations checks.
