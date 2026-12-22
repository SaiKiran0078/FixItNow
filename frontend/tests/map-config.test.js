import test from "node:test";
import assert from "node:assert/strict";
import { getMapTileConfig, getMapTileLayers } from "../src/lib/mapConfig.js";

test("map has an ordered set of HTTPS basemaps with attribution", () => {
  const layers = getMapTileLayers();
  assert.ok(layers.length >= 2);
  for (const layer of layers) {
    assert.match(layer.url, /^https:\/\//);
    assert.match(layer.url, /\{z\}/);
    assert.match(layer.url, /\{x\}/);
    assert.match(layer.url, /\{y\}/);
    assert.ok(layer.attribution.length > 10);
  }
  assert.match(layers[0].url, /tile\.openstreetmap\.org/);
});

test("configured HTTPS tile service is tried before built-in fallbacks", () => {
  const layers = getMapTileLayers({
    VITE_MAP_TILE_URL: "https://tiles.example.test/{z}/{x}/{y}.png",
    VITE_MAP_ATTRIBUTION: "Example Maps",
  });
  assert.equal(layers[0].url, "https://tiles.example.test/{z}/{x}/{y}.png");
  assert.equal(layers[0].attribution, "Example Maps");
  assert.ok(layers.length > 1);
});

test("unsafe, incomplete or blank custom configuration is ignored", () => {
  const layers = getMapTileLayers({
    VITE_MAP_TILE_URL: "http://insecure.example/{z}/{x}/{y}",
    VITE_MAP_ATTRIBUTION: "",
  });
  assert.match(layers[0].url, /^https:\/\//);
  assert.match(layers[0].url, /tile\.openstreetmap\.org/);
  assert.equal(getMapTileConfig().url, layers[0].url);
});

test("the public CARTO raster endpoint is not selected without a supported keyed configuration", () => {
  const urls = getMapTileLayers().map((layer) => layer.url);
  assert.equal(urls.some((url) => /basemaps\.cartocdn\.com/i.test(url)), false);
});

test("CARTO's unauthenticated raster URL is ignored to prevent API-key watermark tiles", () => {
  const layers = getMapTileLayers({
    VITE_MAP_TILE_URL: "https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
    VITE_MAP_ATTRIBUTION: "CARTO",
  });
  assert.match(layers[0].url, /tile\.openstreetmap\.org/);
});
