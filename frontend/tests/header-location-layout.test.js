import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const navbar = await readFile(new URL("../src/components/Navbar.jsx", import.meta.url), "utf8");
const picker = await readFile(new URL("../src/components/LocationPicker.jsx", import.meta.url), "utf8");
const css = await readFile(new URL("../src/styles.css", import.meta.url), "utf8");

test("header groups brand and compact area label, with navigation/actions aligned right", () => {
  assert.match(navbar, /className="nav-brand-group"/);
  assert.match(navbar, /const locationLabel = headerAreaLabel\(selectedLocation\)/);
  assert.match(navbar, /const locationParts = headerAreaParts\(selectedLocation\)/);
  assert.match(navbar, /className="nav-location-label"/);
  assert.match(css, /\.nav-location-label strong\{[^}]*white-space:normal/s);
  assert.match(css, /\.nav-location-label strong\{[^}]*text-overflow:clip/s);
  assert.match(css, /@media\(max-width:900px\)\{[\s\S]*?\.icon-btn\.nav-toggle\{display:inline-grid\}/);
  assert.doesNotMatch(navbar, /DELIVERING AROUND/);
  assert.match(css, /grid-template-areas:\s*"brand actions"\s*"links links"/);
  assert.match(css, /\.nav-brand-group\s*\{[\s\S]*?min-width:\s*max-content/);
  assert.match(css, /\.nav-links\s*\{[\s\S]*?flex-wrap:\s*wrap/);
  assert.match(css, /overflow-wrap:\s*normal/);
});

test("location dialog renders in a portal outside sticky header clipping context", () => {
  assert.match(navbar, /createPortal\(/);
  assert.match(navbar, /document\.body/);
  assert.match(picker, /InvalidateMapSize/);
  assert.match(css, /\.location-modal-backdrop\{position:fixed!important;z-index:100000!important/);
  assert.match(css, /\.location-picker-map\{position:relative;display:block;width:100%;height:clamp/);
});

test("mobile header keeps location with the brand and expands navigation below", () => {
  assert.match(css, /@media\(max-width:760px\)[\s\S]*?\.nav-brand-group\{order:1/);
  assert.match(css, /\.nav-links\{order:3;display:none/);
});


test("mobile dock keeps five destinations in one row across tablet and phone widths", async () => {
  const app = await readFile(new URL("../src/App.jsx", import.meta.url), "utf8");
  assert.match(app, /<span>Home<\/span>/);
  assert.match(app, /<span>Services<\/span>/);
  assert.match(app, /<span>Bookings<\/span>/);
  assert.match(app, /"Saved"/);
  assert.match(app, /<span>Profile<\/span>/);
  assert.match(css, /@media\(max-width:820px\)\{[\s\S]*?\.mobile-dock\{grid-template-columns:repeat\(5,minmax\(0,1fr\)\)/);
});


test("install experience is kept on Home and excluded from the global footer", async () => {
  const footer = await readFile(new URL("../src/components/Footer.jsx", import.meta.url), "utf8");
  const home = await readFile(new URL("../src/pages/Home.jsx", import.meta.url), "utf8");
  const install = await readFile(new URL("../src/components/DownloadApp.jsx", import.meta.url), "utf8");
  assert.doesNotMatch(navbar, /Install app|install-app-link|beforeinstallprompt/);
  assert.match(home, /<DownloadApp\s*\/>/);
  assert.doesNotMatch(footer, /beforeinstallprompt|download-strip|InstallApp/);
  assert.match(install, /beforeinstallprompt/);
  assert.match(install, /event\.prompt\(\)/);
  assert.match(install, /appinstalled/);
  assert.match(css, /\.install-app-section\s*\{/);
});

test("wide desktop navigation uses a single row with compact links", () => {
  assert.match(css, /grid-template-areas:\s*"brand links actions"/);
  assert.match(css, /@media \(min-width: 1321px\)[\s\S]*?flex-wrap: nowrap/);
  assert.match(css, /overflow-x: auto/);
});
