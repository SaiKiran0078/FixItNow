import test from "node:test";
import assert from "node:assert/strict";
import { areaLabelFromAddress, hasAreaName, headerAreaLabel, photonFeatureToPlace } from "../src/lib/location.js";

test("area label prefers neighbourhood and city instead of generic device text", () => {
  assert.equal(areaLabelFromAddress({ neighbourhood: "Madhapur", city: "Hyderabad", state: "Telangana" }), "Madhapur, Hyderabad");
});

test("area label falls back to city and state when neighbourhood is unavailable", () => {
  assert.equal(areaLabelFromAddress({ city: "Hyderabad", state: "Telangana" }), "Hyderabad, Telangana");
});

test("header rejects generic pin labels and keeps a useful compact label", () => {
  assert.equal(hasAreaName("Pinned map location"), false);
  assert.equal(headerAreaLabel({ lat: 17.4, lng: 78.4, label: "Kondapur, Hyderabad, Telangana, India" }), "Kondapur, Hyderabad");
  assert.equal(headerAreaLabel(null), "Choose area");
});

test("navbar detects location silently only when browser permission is already granted", async () => {
  const { readFile } = await import("node:fs/promises");
  const navbar = await readFile(new URL("../src/components/Navbar.jsx", import.meta.url), "utf8");
  assert.match(navbar, /navigator\.permissions\?\.query/);
  assert.match(navbar, /permission\.state !== "granted"/);
  assert.match(navbar, /enableHighAccuracy: true/);
});


test("Photon locality suggestions are converted to compact labels and valid coordinates", () => {
  const place = photonFeatureToPlace({
    geometry: { type: "Point", coordinates: [78.3915, 17.4483] },
    properties: { name: "Kondapur", city: "Hyderabad", state: "Telangana", country: "India" },
  });
  assert.equal(place.label, "Kondapur, Hyderabad");
  assert.equal(place.lat, 17.4483);
  assert.equal(place.lng, 78.3915);
  assert.equal(photonFeatureToPlace({ geometry: { coordinates: [181, 20] }, properties: { name: "Bad" } }), null);
});
