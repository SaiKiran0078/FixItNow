# FixItNow 3.1 — Operational Completion

## Implemented in this release

- Expanded, token-protected admin workspace: live metrics, account search and role/status filters, account suspension/reactivation, booking inspection/cancellation, dispute resolution, refund operations, payout ledger management and audit trail.
- Admin booking, dispute, refund and payout status filters now pass the selected state to the corresponding API list endpoints. Regression tests cover filter request construction and backend filtering.
- Customer support case actions from eligible bookings, plus a customer case-history page.
- Customer partial refund requests for captured payments on cancelled or completed bookings, plus per-booking refund history.
- Refund reservation checks to prevent requested, approved, processing and processed amounts from exceeding the captured amount.
- Razorpay refund submission after administrator approval, signed webhook processing and an explicit manual external-refund reference path.
- Provider payout ledger surfaced in Earnings, with held/eligible/approved/paid/failed states and safe failed-transfer retry to the eligible queue.
- Payout retry path regression test for failed external transfer records.
- Provider and customer notifications for dispute/refund status changes.
- Admin audit records for account, booking, dispute, refund and payout actions.
- Account suspension enforced during login/token use and provider discovery.
- Added responsive operational pages and customer support navigation.
- Added Playwright browser tests for homepage rendering, location dialog/map sizing, mobile navigation, admin token gate, protected-route redirect, and optional authenticated customer/provider/admin workspaces.
- Added a GitHub Actions Chromium E2E workflow using an isolated CI-only PostgreSQL stack and seeded demo accounts.
- Updated API documentation, release notes and operational checklist.

## Financial and settlement limitations

- Razorpay refund submission requires captured payments, server credentials and a valid webhook secret. A refund request is only considered finally processed after gateway confirmation or an explicitly recorded external refund reference.
- Manual external refunds require the administrator to independently verify that funds were returned before recording the reference.
- Provider payout amounts and statuses are an internal settlement ledger. Marking a row paid records a manually executed transfer reference and does not transfer money.
- Automated provider transfers are not enabled. They require Razorpay Route eligibility, linked-account onboarding, KYC/compliance approval and a separately configured transfer workflow.
- Configure `PLATFORM_COMMISSION_BPS` in the root `.env` (1000 = 10%, allowed 0–5000). Review the commission policy before handling real-money transactions.

## Required environment variables

- `ADMIN_DASHBOARD_TOKEN`: at least 32 random characters; grants access to the operations API.
- `ADMIN_REVIEW_TOKEN`: separate reviewer secret for professional verification approvals.
- `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`: configure together for sandbox/live API calls.
- `RAZORPAY_WEBHOOK_SECRET`: required to authenticate payment/refund webhooks.
- `PLATFORM_COMMISSION_BPS`: basis-point fee used for payout ledger calculations.

Keep all secrets in the server-side `.env`. Never use `VITE_` prefixes for admin/payment secrets and never commit `.env`.

## Automated validation run in the build workspace

- Backend pytest: **174 passed, 1 skipped**.
- Frontend Node test suite: **51 passed**.
- Python compile checks: passed.
- Docker Compose YAML parsing: passed.
- Browser E2E suite: tests are included and a CI workflow is configured, but Chromium tests were **not run in this build workspace** because Playwright/browser binaries could not be downloaded while npm registry DNS was unavailable.
- Production Vite/Docker image build: not executed in this build workspace. The project owner previously confirmed the 3.0 Vite/Docker build locally; rebuild the 3.1 package locally after installing dependencies.

## Dependency lockfile note

The npm registry was unreachable while this release was assembled, so the previous 3.0 `package-lock.json` could not safely be regenerated for the new Playwright dependency. It is deliberately not shipped rather than providing a stale lock graph. Run `npm install` once in `frontend` to create a fresh lockfile from `package.json`, then retain that generated lockfile for subsequent builds. Do not use `npm ci` until that new lockfile exists.

Do not interpret static source tests as a substitute for real browser E2E or payment gateway sandbox verification.
