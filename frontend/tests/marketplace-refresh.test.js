import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const home = readFileSync(new URL("../src/pages/Home.jsx", import.meta.url), "utf8");
const css = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");
const providerCard = readFileSync(new URL("../src/components/ProviderCard.jsx", import.meta.url), "utf8");

test("service discovery uses reliable built-in category tiles before live provider results", () => {
  assert.ok(home.indexOf('className="discovery-section"') < home.indexOf('className="marketplace-section"'));
  assert.match(home, /className="service-grid"/);
  assert.match(home, /className="service-icon"/);
  assert.doesNotMatch(home, /images\.unsplash\.com/);
  assert.doesNotMatch(home, /categoryPhoto/);
});

test("category cards continue to filter live providers rather than displaying invented prices", () => {
  assert.match(home, /setParam\("category", item\.slug\)/);
  assert.match(home, /useGet\("\/providers"/);
  assert.match(providerCard, /money\(p\.hourlyRateMinor\)/);
  assert.match(providerCard, /p\.rating/);
  assert.doesNotMatch(home, /<small>\s*₹\s?\d+/);
});

test("service category tiles retain responsive grid layouts", () => {
  assert.match(css, /\.service-grid\s*\{/);
  assert.match(css, /@media\(max-width:650px\)[\s\S]*?service-grid/);
});
