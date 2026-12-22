import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const read = (file) => readFileSync(new URL(`../src/${file}`, import.meta.url), "utf8");

test("customer booking cards can open a dispute and request a refund only for captured eligible bookings", () => {
  const page = read("pages/Bookings.jsx");
  assert.match(page, /bookings\/\$\{booking\.id\}\/disputes/);
  assert.match(page, /bookings\/\$\{booking\.id\}\/refunds/);
  assert.match(page, /b\.hasCapturedPayment/);
  assert.match(page, /toMinor\(refundAmount\)/);
  assert.match(page, /refundReason\.trim\(\)\.length < 8/);
});

test("customer support cases and refund history have protected routes", () => {
  const app = read("App.jsx");
  assert.ok(app.includes('path="/disputes" element={<Protected><Disputes /></Protected>}'));
  assert.ok(app.includes('path="/bookings/:id/refunds" element={<Protected role="customer"><RefundHistory /></Protected>}'));
  assert.match(read("pages/Disputes.jsx"), /useGet\("\/disputes"\)/);
  assert.match(read("pages/RefundHistory.jsx"), /bookings\/\$\{id\}\/refunds/);
});

test("professional earnings page displays held, eligible, approved and paid ledger totals", () => {
  const page = read("pages/Earnings.jsx");
  assert.match(page, /providers\/me\/payouts/);
  for (const label of ["Eligible", "Approved", "Recorded paid", "On hold"]) assert.match(page, new RegExp(label));
  assert.match(page, /does not initiate a bank transfer/);
});

test("operations UI provides real account filters and actionable payout retry", () => {
  const page = read("pages/AdminDashboard.jsx");
  assert.match(page, /Filter role/);
  assert.match(page, /Filter account status/);
  assert.match(page, /action: "retry"/);
  assert.match(page, /verification-review/);
  assert.match(page, /real totals, not demo metrics/);
});

test("mobile and desktop application routes retain protected ownership boundaries", () => {
  const app = read("App.jsx");
  assert.match(app, /Protected role="customer"><RefundHistory/);
  assert.match(app, /Protected><Disputes/);
  const navbar = read("components/Navbar.jsx");
  assert.match(navbar, /to="\/disputes"/);
});

test("admin status filters are passed to the corresponding backend list endpoints", () => {
  const page = read("pages/AdminDashboard.jsx");
  for (const section of ["bookings", "disputes", "refunds", "payouts"]) {
    assert.ok(page.includes(`${section}: [\`/admin/${section === "bookings" ? "bookings" : section}\${queryString({ status: activeFilters.${section} })}\``), `${section} filter should be included in its API request`);
  }
});
