# FixItNow 3.1 browser verification

## Local setup (Windows PowerShell)

1. Ensure Docker Desktop is running and the FixItNow app container is healthy.
2. In `frontend`, install dependencies and Chromium:

```powershell
npm install
npx playwright install chromium
```

3. Run anonymous UI smoke checks:

```powershell
npm run test:e2e
```

The default base URL is `http://127.0.0.1:8001`. Override with `$env:E2E_BASE_URL` for another environment.

## Optional authenticated workspaces

Use dedicated test accounts and a non-production admin token:

```powershell
$env:E2E_CUSTOMER_EMAIL = "customer@demo.test"
$env:E2E_CUSTOMER_PASSWORD = "password123"
$env:E2E_PROVIDER_EMAIL = "ravi@demo.test"
$env:E2E_PROVIDER_PASSWORD = "password123"
$env:E2E_ADMIN_TOKEN = "your-test-admin-token-with-32-or-more-characters"
npm run test:e2e
```

Do not use production account credentials or a production admin token for automated tests. Remove the environment variables when finished.

The current browser suite verifies homepage loading, no uncaught page errors on the public homepage, location-picker map sizing, mobile header overflow/navigation, protected-route redirection, admin-token gating, and optionally the signed-in customer bookings, provider earnings and admin tabs. Backend API integration tests exercise quote, dispute, refund, payout, authorization and concurrency-related business rules.

CI runs the Chromium suite against an isolated Docker Compose stack with temporary CI-only secrets and seeded demo accounts. Browser E2E must pass there before treating a release as browser-verified.
