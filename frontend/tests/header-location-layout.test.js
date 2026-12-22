import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const navbar = await readFile(new URL("../src/components/Navbar.jsx", import.meta.url), "utf8");
const picker = await readFile(new URL("../src/components/LocationPicker.jsx", import.meta.url), "utf8");
const css = await readFile(new URL("../src/styles.css", import.meta.url), "utf8");

test("header groups brand and compact area label, with navigation/actions aligned right", () => {
  assert.match(navbar, /className="nav-brand-group"/);
  assert.match(navbar, /const locationLabel = headerAreaLabel\(selectedLocation\)/);
  assert.doesNotMatch(navbar, /DELIVERING AROUND/);
  assert.match(css, /\.nav-links\{order:2;margin-left:auto/);
  assert.match(css, /\.nav-right\{order:3/);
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
