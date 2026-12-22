/**
 * Map tile providers for FixItNow.
 *
 * The default uses the official OSM raster endpoint for normal, human-driven
 * interactive browsing (visible attribution, browser Referer and cache headers
 * are preserved). Esri is the no-key fallback. CARTO's public raster endpoint
 * is deliberately not auto-selected: it can return an "API KEY REQUIRED" tile
 * as HTTP 200, which Leaflet cannot detect as a tile error.
 *
 * Deployments may provide their own HTTPS tile URL and attribution at build time.
 */
const DEFAULT_LAYERS = [
  {
    label: "OpenStreetMap",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>',
  },
  {
    label: "Esri World Street Map",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    attribution: 'Tiles &copy; Esri — Sources: Esri, HERE, Garmin, FAO, NOAA, USGS, EPA, NPS',
  },
];

function validTemplate(url) {
  return /^https:\/\//i.test(url)
    && url.includes("{z}") && url.includes("{x}") && url.includes("{y}")
    && !/basemaps\.cartocdn\.com/i.test(url);
}

export function getMapTileLayers(env = {}) {
  const customUrl = typeof env.VITE_MAP_TILE_URL === "string" ? env.VITE_MAP_TILE_URL.trim() : "";
  const customAttribution = typeof env.VITE_MAP_ATTRIBUTION === "string" ? env.VITE_MAP_ATTRIBUTION.trim() : "";
  const custom = validTemplate(customUrl) && customAttribution
    ? [{ label: "Configured map provider", url: customUrl, attribution: customAttribution }]
    : [];
  const layers = [...custom, ...DEFAULT_LAYERS];
  return layers.filter((layer, index, all) => all.findIndex((candidate) => candidate.url === layer.url) === index);
}

export function getMapTileConfig(env = {}) {
  const [first] = getMapTileLayers(env);
  return { url: first.url, attribution: first.attribution };
}
