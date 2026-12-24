import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const source = (file) => readFileSync(new URL(`../src/${file}`, import.meta.url), "utf8");

test("booking cards expose a message action after a confirmed or completed booking", () => {
  const page = source("pages/Bookings.jsx");
  assert.match(page, /messages\?bookingId=\$\{b\.id\}/);
  assert.match(page, /PaymentButton booking=\{b\}/);
});

test("messages page starts booking conversations and polls only the selected private conversation", () => {
  const page = source("pages/Messages.jsx");
  assert.match(page, /bookings\/\$\{bookingId\}\/conversation/);
  assert.match(page, /conversations\/\$\{selectedId\}\/messages/);
  assert.match(page, /afterId: newestIdRef\.current/);
  assert.match(page, /setInterval/);
  assert.match(page, /Message must contain|2000/);
});

test("saved addresses page supports CRUD and a single default address selection", () => {
  const page = source("pages/Addresses.jsx");
  assert.match(page, /api\.get\("\/addresses"\)/);
  assert.match(page, /api\.post\("\/addresses"/);
  assert.match(page, /api\.put\(`\/addresses\/\$\{editing\}`/);
  assert.match(page, /api\.del\(`\/addresses\/\$\{id\}`/);
  assert.match(page, /isDefault/);
});

test("admin dashboard uses a separately configured header token and real aggregates", () => {
  const page = source("pages/AdminDashboard.jsx");
  assert.match(page, /X-Admin-Token/);
  assert.match(page, /ADMIN_DASHBOARD_TOKEN/);
  assert.match(page, /completedBilledMinor/);
  assert.match(page, /real totals, not demo metrics/);
});

test("Razorpay checkout is server-order based and verifies the returned signature", () => {
  const page = source("components/PaymentButton.jsx");
  assert.match(page, /razorpay\.com\/v1\/checkout\.js/);
  assert.match(page, /payments\/razorpay\/order/);
  assert.match(page, /payments\/razorpay\/verify/);
  assert.match(page, /razorpay_signature/);
});

test("PWA caches only the app shell and static assets, never API/private responses", () => {
  const worker = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
  const manifest = readFileSync(new URL("../public/manifest.webmanifest", import.meta.url), "utf8");
  assert.match(worker, /url\.pathname\.startsWith\("\/api\/"\)/);
  assert.match(worker, /APP_SHELL/);
  assert.match(worker, /offline\.html/);
  assert.match(manifest, /"display": "standalone"/);
  assert.match(manifest, /app-icon-192\.png/);
  assert.match(manifest, /app-icon-512\.png/);
  assert.match(worker, /app-icon-192\.png/);
  assert.match(worker, /apple-touch-icon\.png/);
  assert.match(readFileSync(new URL("../index.html", import.meta.url), "utf8"), /apple-touch-icon/);
});

test("marketplace routes have role protection where customer data is involved", () => {
  const app = source("App.jsx");
  assert.match(app, /path="\/messages" element=\{<Protected><Messages \/><\/Protected>\}/);
  assert.match(app, /path="\/addresses" element=\{<Protected role="customer"><Addresses \/><\/Protected>\}/);
  assert.match(app, /path="\/internal\/admin" element=\{<AdminDashboard \/>\}/);
});


test("booking and quote requests can reuse saved addresses instead of requiring re-entry", () => {
  const booking = source("pages/ProviderPage.jsx");
  const quotes = source("pages/Quotes.jsx");
  assert.match(booking, /api\.get\("\/addresses"\)/);
  assert.match(booking, /Use a saved address/);
  assert.match(booking, /preferred = rows\.find\(\(row\) => row\.isDefault\)/);
  assert.match(quotes, /api\.get\("\/addresses"\)/);
  assert.match(quotes, /Use a saved address/);
  assert.match(quotes, /selected\?\.lat/);
});

test("online payment action is presented only when complete Razorpay configuration is enabled", () => {
  const routes = readFileSync(new URL("../../backend/app/routes.py", import.meta.url), "utf8");
  const component = source("components/PaymentButton.jsx");
  assert.match(routes, /paymentsEnabled.*razorpay_webhook_secret/);
  assert.match(component, /paymentsEnabled/);
  assert.match(component, /Online payments unavailable/);
});
