# FixItNow API reference

Base URL `http://localhost:8000/api` (the Vite dev server proxies `/api` to it). Interactive OpenAPI docs: `/api/docs`.
Protected endpoints need `Authorization: Bearer <token>`.

**Conventions**
- Errors always look like `{ "error": { "code": "CONFLICT", "message": "That time is no longer available", "details": [{ "field": "address", "message": "…" }]? } }`.
- **Money is integer paise** in every response (`hourlyRateMinor: 45000` = ₹450). The only rupee inputs are the profile's `hourlyRate` (up to 2 decimals) and the search filter `maxRate`.
- Dates are `YYYY-MM-DD`, hours are `0-23` (`endHour` may be `24`). "Today" and "now" are evaluated in `APP_TIMEZONE` (default `Asia/Kolkata`), never in the server's zone.
- Weekdays: `0` = Sunday … `6` = Saturday.
- Malformed ids (`/providers/abc`, `/bookings/0`) are `404`, never `500`.

| Status | Meaning |
|---|---|
| 200 / 201 / 204 | ok / created / no content |
| 400 | a rule about dates or state (past date, more than 60 days ahead, cannot be a provider without a phone…) |
| 401 | not signed in, bad or expired token (also after a password change) |
| 403 | wrong role (a provider booking, a customer editing a profile…) |
| 404 | not found; also for other people's bookings |
| 409 | conflict: slot taken, outside working hours, wrong booking state, duplicate review, cancellation window closed |
| 422 | invalid input, with a readable `message` and per-field `details` |
| 429 | too many credential attempts |

## Meta
`GET /meta` → `{ timezone, today, hour, maxAdvanceDays: 60, maxDurationHours: 8, gstPercent: 18, cancelCutoffHours: 2, paymentsEnabled: false }`. The client uses it so it never disagrees with the server about "today".
`GET /health` → `{ "status": "ok" }`.

## Auth
| Endpoint | Body | Result |
|---|---|---|
| `POST /auth/register` | `{ name, email, password (8+), role: "customer"\|"provider", phone? }`. Providers must send `phone` (7-15 digits). `admin` is never accepted. | `201 { token, user }` · `409` email taken |
| `POST /auth/login` | `{ email, password }` | `{ token, user }` · `401` one message for unknown email and wrong password |
| `GET /auth/me` | | `{ user }` |
| `PATCH /auth/me` | `{ name?, phone? }` (`phone: null` removes it, customers only) | `{ user }` |
| `POST /auth/change-password` | `{ currentPassword, newPassword }` | `{ ok, token, user }`. All older tokens stop working. |

Passwords are stored as salted scrypt hashes. Credential endpoints are rate limited per client (`RATE_LIMIT_MAX`, default 30 per 15 min).
`user` is `{ id, name, email, role, phone }`.

## Categories
`GET /categories` → `{ categories: [{ id, slug, name, icon }] }` (plumber, electrician, cleaner, ac-technician, carpenter, painter, tutor, pest-control, handyman, appliance-repair, washing-machine-repair, refrigerator-repair, water-purifier, locksmith, gardening, movers-packers, cctv-smart-home, solar-inverter).

## Providers
### `GET /providers`: public search (sign in to get `favourite` flags)
| Query | Meaning |
|---|---|
| `category` | category slug |
| `q` | text matched (case-insensitively, literally) against name, headline, bio, city and service |
| `lat`, `lng` | customer location. Both or neither. |
| `radiusKm` | default 25. A provider must be within this **and** within their own `serviceRadiusKm`. |
| `minRating` | compared with the real average (4.25 is not "4.3") |
| `maxRate` | rupees per hour |
| `sort` | `distance` (default with location), `rating` (default otherwise), `price`, `price_desc`, `experience`, `jobs` |
| `favourites=true` | only my favourites (signed in) |
| `limit` (1-100, default 50), `offset` | pagination |

→ `{ providers: [{ id, name, category: {slug,name,icon}, headline, bio, hourlyRateMinor, city, lat, lng, serviceRadiusKm, experienceYears, jobsCompleted, isActive, rating, reviewCount, favourite, distanceKm? }], total, sort }`. Search is a single SQL query (ratings and job counts are joined aggregates).

### `GET /providers/{id}`
`{ provider, availability: [{weekday,startHour,endHour}], ratingBreakdown: {"1":0…"5":7}, reviews: [{ id, rating, comment, customerName: "Asha M.", reply, repliedAt, createdAt }] }` · `404` if inactive, unknown or malformed.

### `GET /providers/{id}/slots?date=YYYY-MM-DD&duration=1`
`{ date, durationHours, dayOff, slots: [{ startHour, label: "09:00 - 10:00" }] }`. A start hour is listed only if all `duration` hours fit in the working window, are not held by another booking, are not a day off and (today) have not started. Past dates and dates more than 60 days ahead → `400`.

### `GET /providers/{id}/calendar?days=14&duration=1`
`{ days: [{ date, free, dayOff }] }`: how many start times are free on each day (three queries however many days).

### Provider's own profile (provider role, otherwise `403`)
- `GET /providers/me` → `{ profile }` (`null` before setup). `PUT /providers/me`:
```json
{ "categorySlug": "plumber", "headline": "Expert plumber for leaks", "bio": "10 years", "hourlyRate": 499.5,
  "city": "New Delhi", "lat": 28.6139, "lng": 77.209, "serviceRadiusKm": 15, "experienceYears": 8, "isActive": true,
  "availability": [{ "weekday": 1, "startHour": 9, "endHour": 17 }] }
```
One window per weekday, `endHour > startHour`. Shrinking your hours so that an upcoming pending/confirmed booking no longer fits → `409` naming the booking.
- `GET /providers/me/earnings` → `{ totals: { jobs, hours, subtotalMinor, gstMinor, totalMinor }, thisMonthSubtotalMinor, byMonth: [last 6 × { month, subtotalMinor }], averageJobSubtotalMinor, upcoming: { pendingRequests, confirmedJobs, expectedSubtotalMinor } }`.
- `GET /providers/me/time-off`, `POST /providers/me/time-off { date, reason? }` (`201`), `DELETE /providers/me/time-off/{id}` (`204`). A day off blocks all slots that day. Dates with pending/confirmed bookings → `409`.

## Favourites (customers)
`GET /favourites` → `{ providers }` · `PUT /favourites/{providerId}` → `{ favourite: true }` (idempotent) · `DELETE /favourites/{providerId}` → `{ favourite: false }`. Providers get `403`.

## Bookings
### `POST /bookings` (customer)
```json
{ "providerId": 1, "date": "2026-11-02", "startHour": 10, "durationHours": 2, "address": "12 MG Road, Delhi", "notes": "Kitchen tap leaking" }
```
`durationHours` 1-8, default 1. → `201 { booking }`.
`400` past date / hour already started / more than 60 days ahead / runs past midnight · `409` outside working hours, weekday not worked, day off, any hour already held (including partial overlaps), or you already have another booking at that time · `403` providers · `404` unknown provider.
The provider's hourly rate is copied into the booking (`rateMinor`), so later price changes never alter it.

A booking: `{ id, status, date, startHour, durationHours, timeLabel, address, notes, rateMinor, hoursWorked, estimatedMinor, providerId, providerName, customerName, category, categoryIcon, reviewed, reviewRating, reviewComment, reviewReply, canComplete, canCancel, cancelledBy, cancelReason, contactPhone, createdAt }`. `contactPhone` is the other party's number, only while `confirmed` or `completed`. `canComplete` / `canCancel` tell the UI which buttons to enable.

### `GET /bookings?status=&limit=100`
Customers see bookings they made, providers those they received. `status` is a status or `upcoming` / `past`. Unanswered pending requests whose start time has passed are first marked `expired` and their hours released.

### `GET /bookings/{id}`
### `PATCH /bookings/{id}/status`
`{ "action": "complete", "hoursWorked": 2, "reason": "…" }`

| action | who | from | timing rule |
|---|---|---|---|
| `confirm` | provider | pending | before the start |
| `reject` | provider | pending | before the start |
| `complete` | provider | confirmed | only once the start time has been reached; `hoursWorked` 1-12 (default: booked duration) |
| `cancel` | either | pending, confirmed | not after the start. A customer cancels a *confirmed* job up to `CANCEL_CUTOFF_HOURS` (2) before it starts. `reason` is optional and shown to the other party. |

Wrong role → `403` · wrong state / timing, or the booking changed at the same moment → `409` · not your booking → `404`. Cancelled, rejected and expired bookings release their hours immediately.

### `GET /bookings/{id}/invoice` (after completion)
```json
{ "invoice": { "number": "FIN-000001", "date": "2026-11-02", "issuedOn": "2026-11-02", "timeLabel": "10:00 - 12:00",
  "customer": "Asha", "provider": "Ravi Kumar", "providerCity": "New Delhi", "service": "Plumber", "address": "…",
  "hours": 2, "rateMinor": 49900, "subtotalMinor": 99800, "gstPercent": 18, "gstMinor": 17964, "totalMinor": 117764 } }
```
GST is rounded half up on integers. `409` before completion.

### `POST /bookings/{id}/review` (customer, completed, once)
`{ "rating": 5, "comment": "Fixed my leak fast" }` → `201` · `409` already reviewed / not completed · `422` rating outside 1-5.
### `POST /bookings/{id}/review/reply` (the provider, once)
`{ "reply": "Thank you!" }` → `201` · `409` no review yet / already replied.

## Notifications
`GET /notifications` → `{ notifications: [{ id, kind, title, body, bookingId, read, createdAt }], unread }` (newest 50).
`POST /notifications/read` with `{ "ids": [1,2] }` or `{}` for all → `{ unread }`. Only your own rows are touched.
Kinds: `booking_requested`, `booking_confirmed`, `booking_rejected`, `booking_completed`, `booking_cancelled`, `booking_expired`, `review_received`, `review_reply`. You are never notified of your own action.

## Marketplace workflows

`GET /meta` now also returns `paymentsEnabled`. It is `true` only when the server has a Razorpay key ID, key secret and webhook secret configured. The frontend hides the online-payment action when settlement confirmation cannot be enabled.

### Private booking conversations
- `POST /bookings/{bookingId}/conversation` — the customer or assigned professional opens/reuses a conversation after the booking is confirmed or completed.
- `GET /conversations` — only conversations in which the signed-in user is a participant.
- `GET /conversations/{conversationId}/messages?afterId=0` — read up to 100 messages after an optional ID; reading marks messages from the other participant as read.
- `POST /conversations/{conversationId}/messages` with `{ "body": "…" }` — sends plain text (1–2,000 characters) to the other booking participant. The current implementation uses REST polling from the UI; WebSocket push, typing indicators and file attachments are not included.

### Saved customer addresses
- `GET /addresses` — list only the signed-in customer's saved service addresses.
- `POST /addresses` — create a saved address with label, full address, city, PIN code, landmark, optional coordinates and optional default flag.
- `PUT /addresses/{addressId}` — update an address owned by the signed-in customer.
- `DELETE /addresses/{addressId}` — delete an address owned by the signed-in customer.

The default address is loaded into direct-booking and quote-request forms when available. The user can still edit the address or enter a one-off location.

### Razorpay payments (sandbox-first)
- `GET /bookings/{bookingId}/payments` — customer payment records for that booking.
- `POST /bookings/{bookingId}/payments/razorpay/order` — creates/reuses a server-side Razorpay order for a confirmed or completed booking. The amount is computed by the backend in integer paise.
- `POST /payments/razorpay/verify` with `{ "orderId", "paymentId", "signature" }` — verifies the checkout signature and records an `authorized` state. It does not mark the payment captured.
- `POST /payments/razorpay/webhook` — verifies `X-Razorpay-Signature`, handles gateway event IDs idempotently and updates authorized/captured/failed/refunded statuses. Configure the gateway webhook URL to `https://YOUR_HOST/api/payments/razorpay/webhook` and subscribe to `payment.authorized`, `payment.captured`, `payment.failed`, `refund.processed`, and `refund.failed`.

Set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` and `RAZORPAY_WEBHOOK_SECRET` in the server environment. Payments remain unavailable until all three are configured. Test with Razorpay sandbox credentials before considering live payments. Refund initiation, webhook reconciliation and the internal provider payout ledger are described in the operational section below. Actual linked-account payouts are not enabled by this ledger.

### Operations dashboard
`GET /admin/dashboard` requires `X-Admin-Token: <ADMIN_DASHBOARD_TOKEN>`. It returns aggregate counts, recent bookings and the latest audit events. Set the token to a random secret of at least 32 characters and never put it in frontend code or version control. The admin list endpoints accept `status` filters where relevant; `/admin/users` also accepts `q` and `role`.

## Operational routes

All `/admin/*` operations require the `X-Admin-Token` header to match the server-side `ADMIN_DASHBOARD_TOKEN`. Never place that token in public frontend build variables.

- `GET /admin/users` — search and filter accounts by role and active/suspended status.
- `PATCH /admin/users/{user_id}/status` — suspend or reactivate an account with an audit note.
- `GET /admin/bookings` and `POST /admin/bookings/{booking_id}/cancel` — inspect bookings and cancel eligible pending/confirmed bookings.
- `GET /admin/disputes` and `PATCH /admin/disputes/{dispute_id}` — review and resolve booking-linked support cases.
- `GET /admin/refunds`, `PATCH /admin/refunds/{refund_id}`, and `POST /admin/refunds/{refund_id}/process` — approve/reject refund requests, record externally executed refunds, or submit an approved captured-payment refund to Razorpay.
- `GET /admin/payouts` and `PATCH /admin/payouts/{payout_id}` — manage the internal settlement ledger. `mark_paid` only records a transfer reference entered by an administrator; it does not initiate a bank transfer.
- `POST /bookings/{booking_id}/disputes` and `GET /disputes` — participant-only support case creation and history.
- `POST /bookings/{booking_id}/refunds` and `GET /bookings/{booking_id}/refunds` — customer-only refund requests and history.
- `GET /providers/me/payouts` — provider-only payout ledger and totals.

Razorpay refunds require a captured payment, server credentials and webhook verification. The refund is not treated as finally processed until the gateway response/webhook confirms it. Actual provider payouts require a separate supported Razorpay Route linked-account onboarding and transfer integration. The current payout ledger does not move funds.

## Quote requests
- `GET /quote-requests`, `POST /quote-requests` (`categorySlug`, `title`, `description`, `address`, `city`, optional `lat`, `lng`, `photos`).
- `GET /quote-requests/{request_id}`
- `POST /quote-requests/{request_id}/quotes` — a professional sends an estimate.
- `POST /quote-requests/{request_id}/quotes/{quote_id}/accept`
- `POST /quote-requests/{request_id}/cancel`

## Job tracking
`GET /bookings/{booking_id}/tracking` and `PATCH /bookings/{booking_id}/tracking` read and update the visit progress and optional shared location.

## Professional verification
- `GET /providers/me/verification`, `POST /providers/me/verification` (`identityDocumentType`, `identityName`, optional `certificateTitle`, `certificateIssuer`, `experienceYears`, `portfolioUrl`).
- `GET /admin/verifications/pending` and `PATCH /admin/verifications/{verification_id}` require the `X-Review-Token` header matching `ADMIN_REVIEW_TOKEN`.
