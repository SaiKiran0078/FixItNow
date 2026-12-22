import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = (path) => readFileSync(new URL(`../src/${path}`, import.meta.url), "utf8");

test("quote requests support customer photo upload and provider estimates", () => {
  const page = src("pages/Quotes.jsx");
  assert.match(page, /New quote request/);
  assert.match(page, /Publish request/);
  assert.match(page, /Choose photos/);
  assert.match(page, /JPG, PNG or WebP/);
  assert.match(page, /Send estimate|Submit estimate|Send quote/);
  assert.match(page, /quote-requests\/\$\{id\}/);
});

test("repair photos are re-encoded through canvas before upload to strip EXIF and GPS metadata", () => {
  const page = src("pages/Quotes.jsx");
  assert.match(page, /createImageBitmap\(file, \{ imageOrientation: "from-image" \}\)/);
  assert.match(page, /canvas\.toBlob/);
  assert.match(page, /2048/);
});

test("quote requests preserve valid zero-valued coordinates instead of treating them as missing", () => {
  const page = src("pages/Quotes.jsx");
  assert.match(page, /hasCoordinates = form\.lat !== null/);
  assert.doesNotMatch(page, /if \(!body\.lat \|\| !body\.lng\)/);
});

test("job tracking supports sequential progress and optional active-page GPS sharing", () => {
  const page = src("pages/Tracking.jsx");
  assert.match(page, /Mark on the way/);
  assert.match(page, /Mark arrived/);
  assert.match(page, /Share my location/);
  assert.match(page, /watchPosition/);
  assert.match(page, /Stop sharing/);
  assert.match(page, /Open map/);
});

test("verification console requires a reviewer token and explicit approval action", () => {
  const page = src("pages/VerificationReview.jsx");
  assert.match(page, /X-Review-Token/);
  assert.match(page, /Approve verified/);
  assert.match(page, /Reject \/ request changes/);
  assert.match(page, /never persisted in browser storage/i);
});

test("new workflow pages are registered behind the intended route protections", () => {
  const app = src("App.jsx");
  assert.match(app, /path="\/quotes" element=\{<Protected><Quotes \/><\/Protected>\}/);
  assert.match(app, /path="\/bookings\/:id\/track" element=\{<Protected><Tracking \/><\/Protected>\}/);
  assert.match(app, /path="\/internal\/verification-review" element=\{<VerificationReview \/>\}/);
});
