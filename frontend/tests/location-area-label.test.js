import test from "node:test";
import assert from "node:assert/strict";
import { areaLabelFromAddress, hasAreaName, headerAreaLabel, headerAreaParts, photonFeatureToPlace } from "../src/lib/location.js";

test("area label prefers neighbourhood and city instead of generic device text", () => {
  assert.equal(areaLabelFromAddress({ neighbourhood: "Madhapur", city: "Hyderabad", state: "Telangana" }), "Madhapur, Hyderabad");
});

test("area label falls back to city alone when neighbourhood is unavailable", () => {
  assert.equal(areaLabelFromAddress({ city: "Hyderabad", state: "Telangana" }), "Hyderabad");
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


test("header exposes locality and city separately so the primary area is never ellipsized", () => {
  assert.deepEqual(headerAreaParts({ lat: 17.4, lng: 78.4, label: "Habeeb Nagar, Hyderabad, Telangana, India" }), {
    primary: "Habeeb Nagar", secondary: "Hyderabad",
  });
  assert.deepEqual(headerAreaParts({ lat: 17.4, lng: 78.4, label: "Hyderabad, Telangana" }), {
    primary: "Hyderabad", secondary: "",
  });
});


test("place labels keep the locality and city but omit state-only suffixes", () => {
  const cityOnly = photonFeatureToPlace({
    geometry: { type: "Point", coordinates: [78.4867, 17.385] },
    properties: { city: "Hyderabad", state: "Telangana", country: "India" },
  });
  assert.equal(cityOnly.label, "Hyderabad");
});
