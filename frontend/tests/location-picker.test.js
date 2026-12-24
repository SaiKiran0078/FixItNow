import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const navbar = await readFile(new URL("../src/components/Navbar.jsx", import.meta.url), "utf8");
const picker = await readFile(new URL("../src/components/LocationPicker.jsx", import.meta.url), "utf8");
const home = await readFile(new URL("../src/pages/Home.jsx", import.meta.url), "utf8");
const register = await readFile(new URL("../src/pages/Register.jsx", import.meta.url), "utf8");
const css = await readFile(new URL("../src/styles.css", import.meta.url), "utf8");

test("header exposes a location picker and broadcasts confirmed coordinates to search", () => {
  assert.match(navbar, /className="nav-location"/);
  assert.match(navbar, /fixitnow:location-selected/);
  assert.match(home, /fixitnow:location-selected/);
  assert.match(home, /next\.set\("city", "me"\)/);
  assert.match(home, /hasSavedLocation\(\) \? "me"/);
});

test("location can be set with high-accuracy GPS or a draggable, clickable map pin", () => {
  assert.match(picker, /enableHighAccuracy: true/);
  assert.match(picker, /draggable/);
  assert.match(picker, /useMapEvents/);
  assert.match(picker, /searchPlaceSuggestions/);
  assert.match(picker, /location-search-results/);
  assert.match(picker, /setTimeout\(\(\) => \{ loadSuggestions\(query\); \}, 650\)/);
  assert.match(picker, /toFixed\(6\)/);
});

test("signup intent choices render side by side at full card width", () => {
  assert.match(register, /Offer services/);
  assert.match(register, /Book services/);
  assert.match(css, /\.auth-card \.seg\s*\{[^}]*grid-template-columns:1fr 1fr/s);
});


test("location picker presents Photon place suggestions while typing and cancels stale searches", async () => {
  assert.match(picker, /searchPlaceSuggestions/);
  assert.match(picker, /aria-autocomplete="list"/);
  assert.match(picker, /AbortController/);
  assert.match(picker, /lastSearchStarted/);
  assert.match(picker, /role="listbox"/);
  const main = await readFile(new URL("../../backend/app/main.py", import.meta.url), "utf8");
  assert.match(main, /connect-src[^\n]*photon\.komoot\.io/);
});

test("main professional map focuses the selected area instead of fitting distant provider pins", async () => {
  const mapView = await readFile(new URL("../src/components/MapView.jsx", import.meta.url), "utf8");
  assert.match(mapView, /An explicitly selected customer location always wins over provider fitBounds/);
  assert.match(mapView, /map\.setView\(\[Number\(focus\.lat\), Number\(focus\.lng\)\], focusZoom/);
  assert.match(home, /focus=\{cityName === "me" && validMapPoint\(origin\) \? origin : cityFocus\}/);
});


test("location suggestions keep their width and readable rows on desktop and mobile", () => {
  assert.match(css, /\.location-search-results\{[^}]*flex:0 0 auto/s);
  assert.match(css, /\.location-search-results\{[^}]*width:100%/s);
  assert.match(css, /\.location-search-results button\{[^}]*min-height:52px/s);
  assert.match(css, /\.location-search-results button span\{[^}]*white-space:normal/s);
  assert.match(css, /\.location-search-results button small\{[^}]*overflow-wrap:anywhere/s);
  assert.match(css, /@media\(max-width:760px\)\{\s*\.location-search-results\{max-height:min\(300px,40dvh\)\}/);
});
