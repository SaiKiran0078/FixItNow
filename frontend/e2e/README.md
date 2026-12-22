# Browser E2E smoke tests

These Playwright tests exercise the running FixItNow app through a real Chromium browser. They are intentionally separate from the fast dependency-free `npm test` suite.

## One-time setup on Windows PowerShell

From `frontend`:

```powershell
npm install
npx playwright install chromium
```

Start FixItNow in another terminal and wait for the app container to become healthy. The default test base URL is `http://127.0.0.1:8001`.

## Run

```powershell
npm run test:e2e
```

To test another URL:

```powershell
$env:E2E_BASE_URL = "http://localhost:8001"
npm run test:e2e
Remove-Item Env:E2E_BASE_URL
```

The suite checks homepage rendering, location dialog/map sizing, mobile navigation/overflow, admin token gating and protected-route redirects. Authenticated booking/payment and full admin action journeys are covered by backend API integration tests; run those against an isolated test database and Razorpay sandbox before launch.

HTML output is written to `playwright-report`, with traces and screenshots under `test-results` on failures. These folders are generated artifacts and are not included in the release ZIP.

## Optional authenticated browser checks

For the seeded account and protected admin checks, set these environment variables before running the suite:

```powershell
$env:E2E_CUSTOMER_EMAIL = "customer@example.test"
$env:E2E_CUSTOMER_PASSWORD = "your-test-password"
$env:E2E_PROVIDER_EMAIL = "provider@example.test"
$env:E2E_PROVIDER_PASSWORD = "your-test-password"
$env:E2E_ADMIN_TOKEN = "your-admin-dashboard-token"
npm run test:e2e
```

Only use dedicated test accounts and a non-production admin token. Tests requiring credentials are skipped when the corresponding environment variables are absent. Remove them after testing:

```powershell
Remove-Item Env:E2E_CUSTOMER_EMAIL, Env:E2E_CUSTOMER_PASSWORD, Env:E2E_PROVIDER_EMAIL, Env:E2E_PROVIDER_PASSWORD, Env:E2E_ADMIN_TOKEN -ErrorAction SilentlyContinue
```
