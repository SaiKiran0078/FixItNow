# FixItNow 3.1 — Operational Completion

This release adds customer support cases and refund requests, administrative account and booking controls, dispute resolution, refund processing, and an auditable professional payout ledger. See `FIXITNOW-3.1-IMPLEMENTATION-STATUS.md` for implemented workflows and operational limitations.

# FixItNow 3.0 — Home-services marketplace

FixItNow is a customer-to-professional home-services marketplace built with React 18, Vite, FastAPI and PostgreSQL (SQLite is also supported for local development). The 3.0 implementation extends the 2.5.6 application without replacing its authentication, provider catalogue, map discovery, booking, quote, tracking, review or verification foundations.

## Main capabilities

### Customer experience
- Search and compare local service professionals by category, locality, rating, rate and distance.
- Interactive Leaflet map with real provider-published coordinates, selected-area focus and map/list synchronization.
- Photo-based repair quote requests and professional estimates.
- Date and time selection using provider availability and server-side booking conflict checks.
- Saved service addresses. The default address is offered in direct booking and quote request forms, with manual override.
- Booking status, invoice, reviews, favourites and notifications.
- Private booking conversations with the assigned professional (REST polling, text-only in this release).
- Optional Razorpay checkout, disabled until server credentials and webhook secret are configured.

### Professional experience
- Provider profile, service category, price, radius and weekly working hours.
- Quote opportunities and estimate submission.
- Booking acceptance, rejection, completion and time-off management.
- Booking-linked customer messaging.
- Earnings summary, reviews and optional location sharing during an active job.
- Verification submission and reviewer decision workflow.

### Operations and platform
- Separate token-protected, read-only operational dashboard with live database aggregates, recent bookings and audit events.
- Manual verification reviewer console.
- Runtime database schema initialization that adds missing 3.0 tables without dropping existing tables or records.
- PWA app shell and static-asset caching. API and private user responses are not cached by the service worker.
- Separate light and dark themes, responsive desktop/mobile navigation and accessible loading/error states.

## New 3.0 workflows

- Private messages are created from a confirmed or completed booking. Only the booking's customer and assigned professional can access the conversation.
- Saved customer addresses are stored per account and protected by customer ownership checks.
- Razorpay orders are created server-side. Checkout signatures are verified, while the final captured state is driven by a signed, idempotent gateway webhook. The application does not mark a payment paid merely because the browser redirects.
- The operations dashboard is protected by a separate high-entropy `ADMIN_DASHBOARD_TOKEN`. It is read-only in this release.

## Local development

Terminal 1 — backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Terminal 2 — frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to the backend at `http://localhost:8000`.

## Docker deployment

1. Copy `.env.example` to `.env` and replace the database password and JWT secret with independently generated secrets.
2. Optionally configure the review/admin tokens and Razorpay sandbox credentials as described below.
3. Start Docker Desktop, then run from the project root:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

The default published application port is `8001`. Open `http://localhost:8001`.

For updates, rebuild and recreate only the app service when the database schema is backward compatible:

```powershell
docker compose build app
docker compose up -d --no-deps --force-recreate app
```

Preserve the existing `.env` and PostgreSQL volume. Never run `docker compose down -v` as an upgrade step.

## Optional integrations

### Professional verification review

Set `ADMIN_REVIEW_TOKEN` to a random secret of at least 32 characters. Open `/internal/verification-review` and provide the token when prompted. Verification decisions are recorded in the admin audit log.

### Operations dashboard

Set a separate random secret in `ADMIN_DASHBOARD_TOKEN` (at least 32 characters). Open `/internal/admin` and enter it at runtime. The dashboard token is not written to local storage.

### Razorpay sandbox

Set all three server-only variables:

```dotenv
RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...
```

Configure a Razorpay webhook to `https://YOUR_HOST/api/payments/razorpay/webhook` for `payment.authorized`, `payment.captured`, `payment.failed`, and `refund.processed`. Use sandbox credentials and test webhook delivery before enabling live payments. Payout transfers, refund initiation UI and financial reconciliation tooling are not included yet.

## API and architecture

- API docs: `/api/docs`
- API reference: [docs/API.md](docs/API.md)
- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Production checklist: [docs/PRODUCTION-CHECKLIST.md](docs/PRODUCTION-CHECKLIST.md)
- 3.0 implementation status: [FIXITNOW-3.0-IMPLEMENTATION-STATUS.md](FIXITNOW-3.0-IMPLEMENTATION-STATUS.md)

## Tests

```powershell
cd backend
python -m pytest -q

cd ..\frontend
npm test
npm run build
```

The source test suite covers backend services and workflows plus dependency-free frontend source/behaviour checks. A passing unit suite does not replace real-browser end-to-end testing or a payment-gateway sandbox test.

## Known release boundaries

This release adds booking conversations, saved addresses, an optional sandbox-first Razorpay flow, a read-only operations dashboard and PWA shell. It does not yet include WebSocket messaging, message attachments, admin CRUD for every marketplace entity, dispute/refund initiation, partner payout transfers, an AI repair assistant, membership/referral accounting, maintenance reminder scheduling or native Android packaging. Payment activation requires valid external Razorpay credentials. Production build, Docker build and live browser tests must be run in the deployment environment before production use.

## Security

- `.env` and real credentials must never be committed or included in release archives.
- Use a unique production `JWT_SECRET` of at least 32 random characters.
- Use separate secrets for verification review and operations dashboard.
- Do not enable live payments before webhook delivery/signature validation is confirmed.
- Keep the PostgreSQL volume and take backups before schema upgrades.
