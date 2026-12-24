# Operational capabilities and limitations

## Admin operations
- Live marketplace KPIs and finance summaries from database records.
- User search/role/status filters with suspend/reactivate controls and audit reasons.
- Booking list/status filters and guarded cancellation that releases reserved slots.
- Dispute list/status filters and resolution workflow with required closure notes.
- Refund list/status filters, approval/rejection, Razorpay processing and manually recorded external refunds.
- Payout list/status filters, approve/hold/release/failed/retry actions and transfer-reference reconciliation.
- CSV exports for operational lists and an admin audit trail.

## Customer and professional operations
- Customer support case creation and support-case history.
- Partial refund request and refund history for eligible captured payments.
- Professional payout ledger and held/eligible/approved/paid totals.
- Customer and professional notifications for support and refund updates.

## Reliability and browser testing
- Corrected admin status filter query parameters and added regression coverage.
- Added failed-payout retry coverage and gateway-refund webhook test coverage.
- Added optional authenticated Playwright checks for customer bookings, professional earnings and admin workspace tabs.
- Added Chromium E2E workflow in GitHub Actions with an isolated seeded CI database.

## Financial limitations
The payout ledger records manually executed transfers; it does not initiate transfers. Actual automated payouts require provider linked-account onboarding and a supported transfer product. Refund gateway processing needs Razorpay credentials and webhook configuration.

## Payment configuration

- `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`: configure together for Razorpay API operations.
- `RAZORPAY_WEBHOOK_SECRET`: required to authenticate payment and refund webhooks.
- `PLATFORM_COMMISSION_BPS`: basis-point commission used for payout ledger calculations.

Keep payment credentials and webhook secrets in environment variables. Do not commit secrets or use production credentials in automated tests.
