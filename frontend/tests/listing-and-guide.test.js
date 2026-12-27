import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { OTHER_CITY, accountError, blankListing, restoreDraft, stepError, toProfileBody } from "../src/lib/listing.js";
import { HOW_STEPS } from "../src/lib/howItWorks.js";

const src = (path) => readFileSync(new URL(`../src/${path}`, import.meta.url), "utf8");
const complete = () => ({ ...blankListing(), categorySlug: "plumber", headline: "Leaks fixed fast", hourlyRate: "450.50" });

test("header links to real pages so the active underline works for both new entries", () => {
  const navbar = src("components/Navbar.jsx");
  assert.match(navbar, /<NavLink to="\/how-it-works" className=\{linkClass\}>/);
  assert.match(navbar, /<NavLink to="\/offer-service" className=\{linkClass\}>List your service/);
  const app = src("App.jsx");
  assert.match(app, /path="\/how-it-works"/);
  assert.match(app, /path="\/offer-service"/);
});

test("listing steps reject incomplete or out-of-range input", () => {
  assert.ok(stepError(0, blankListing()));
  for (const step of [0, 1, 2]) assert.equal(stepError(step, complete()), "");
  for (const hourlyRate of ["", "49", "100001", "abc"]) assert.ok(stepError(1, { ...complete(), hourlyRate }), hourlyRate);
  assert.ok(stepError(1, { ...complete(), cityChoice: OTHER_CITY, cityName: "Jaipur" }), "an unlisted city needs a map pin");
  const form = complete();
  form.hours[1] = { on: true, start: 18, end: 9 };
  assert.ok(stepError(2, form));
});

test("listing converts to the profile request the server expects", () => {
  const body = toProfileBody(complete());
  assert.equal(body.hourlyRate, 450.5);
  assert.equal(body.city, "New Delhi");
  assert.equal(body.availability.length, 6);
  assert.deepEqual(body.availability[0], { weekday: 1, startHour: 9, endHour: 18 });
});

test("damaged drafts are ignored and account fields are never persisted", () => {
  assert.deepEqual(restoreDraft("{oops"), blankListing());
  assert.equal(restoreDraft('{"headline":7,"hours":{"1":{"on":"yes"}}}').headline, "");
  assert.doesNotMatch(src("pages/OfferService.jsx"), /safeStorage\.set\([^)]*account/);
});

test("account checks and demo credentials", () => {
  const good = { name: "Asha Rao", email: "asha@example.com", phone: "+91 98765 43210", password: "longenough" };
  assert.equal(accountError(good), "");
  assert.ok(accountError({ ...good, phone: "123" }));
  assert.ok(accountError({ ...good, password: "short" }));
  assert.match(src("pages/Login.jsx"), /import\.meta\.env\.DEV && <p[^>]*>Demo:/);
});

test("every icon used by the instructions exists", () => {
  const icons = src("components/Icon.jsx");
  for (const step of [...HOW_STEPS.customer, ...HOW_STEPS.provider]) assert.match(icons, new RegExp(`(^|\\s)"?${step.icon}"?:`, "m"), step.icon);
});
