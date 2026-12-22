import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const css = await readFile(new URL("../src/styles.css", import.meta.url), "utf8");
const hooks = await readFile(new URL("../src/hooks/hooks.js", import.meta.url), "utf8");

test("light theme explicitly restyles the dark reference-inspired hero", () => {
  for (const selector of [".market-hero", ".hero-spotlight", ".market-search", ".quick-task-row button", ".spotlight-stats strong"]) {
    assert.match(css, new RegExp(`:root\\[data-theme=\\"light\\"\\] ${selector.replaceAll(".", "\\.")}`));
  }
  assert.match(css, /:root\[data-theme="light"\] \.market-hero\s*\{[^}]*background:/s);
});

test("light theme restyles the map dashboard and Leaflet controls", () => {
  for (const selector of [".map-pane", ".map-category-scroll button", ".map-location-action", ".map .leaflet-control-zoom a", ".map-no-pins", ".map-unavailable-panel", ".map-caption"]) {
    assert.match(css, new RegExp(`:root\\[data-theme=\\"light\\"\\] ${selector.replaceAll(".", "\\.")}`));
  }
});

test("light theme covers shared surfaces, mobile controls and native inputs", () => {
  for (const selector of [".service-tile", ".how-step", ".provider-invite", ".mobile-dashboard-switch", ".mobile-dock", "input", "select", "textarea"]) {
    assert.match(css, new RegExp(`:root\\[data-theme=\\"light\\"\\] ${selector.replaceAll(".", "\\.")}`));
  }
});

test("saved or OS-selected theme is applied before the first app paint", () => {
  assert.match(hooks, /document\.documentElement\.setAttribute\("data-theme", initial\)/);
  assert.match(hooks, /safeStorage\.set\(THEME_KEY, n\)/);
});
