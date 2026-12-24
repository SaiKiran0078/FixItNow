const INDIAN_STATES_AND_UTS = new Set([
  "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa", "gujarat", "haryana",
  "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", "maharashtra", "manipur",
  "meghalaya", "mizoram", "nagaland", "odisha", "punjab", "rajasthan", "sikkim", "tamil nadu",
  "telangana", "tripura", "uttar pradesh", "uttarakhand", "west bengal", "andaman and nicobar islands",
  "chandigarh", "dadra and nagar haveli and daman and diu", "delhi", "jammu and kashmir", "ladakh",
  "lakshadweep", "puducherry",
]);

const PLACEHOLDER_LABELS = new Set([
  "current device location", "pinned map location", "pinned location",
  "finding nearby area…", "finding nearby area...", "area name unavailable",
  "selected area", "resolving area…", "resolving area...",
]);

const clean = (value) => typeof value === "string" ? value.trim().replace(/\s+/g, " ") : "";
const same = (a, b) => clean(a).toLocaleLowerCase() === clean(b).toLocaleLowerCase();

/** Convert geocoder address fields into a compact neighbourhood + city label. */
export function areaLabelFromAddress(address = {}, displayName = "") {
  const neighbourhood = address.neighbourhood || address.suburb || address.quarter || address.residential || address.hamlet;
  const city = address.city || address.town || address.village || address.municipality || address.city_district || address.county;
  const primary = clean(neighbourhood || address.village || address.town || address.city_district || address.municipality || address.city || address.county);
  // Show the city as the fallback when no neighbourhood is available; state names add clutter to the header.
  const secondary = clean(neighbourhood && city && !same(primary, city) ? city : "");
  const parts = [primary, secondary].filter(Boolean);
  if (parts.length) return parts.slice(0, 2).join(", ");

  // Some search results omit structured address fields. Keep a short readable fallback.
  const fallback = clean(displayName).split(",").map(clean).filter(Boolean);
  return fallback.slice(0, 2).join(", ");
}

export function hasAreaName(label) {
  const value = clean(label);
  return Boolean(value && !PLACEHOLDER_LABELS.has(value.toLocaleLowerCase()));
}

export function headerAreaParts(location) {
  if (!location || !Number.isFinite(location.lat) || !Number.isFinite(location.lng)) return { primary: "Choose area", secondary: "" };
  if (!hasAreaName(location.label)) return { primary: "Area unavailable", secondary: "" };
  const [primary, rawSecondary = ""] = clean(location.label).split(",").map(clean).filter(Boolean).slice(0, 2);
  const secondary = INDIAN_STATES_AND_UTS.has(rawSecondary.toLocaleLowerCase()) ? "" : rawSecondary;
  return { primary: primary || "Choose area", secondary };
}

/** Kept as a compact string helper for tests and non-visual consumers. */
export function headerAreaLabel(location) {
  const { primary, secondary } = headerAreaParts(location);
  return [primary, secondary].filter(Boolean).join(", ");
}

/** Resolve a point to a human-readable neighbourhood/city using Nominatim. */
export async function reverseGeocodeArea(lat, lng, { signal } = {}) {
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) {
    throw new Error("A valid map location is required.");
  }
  const url = new URL("https://nominatim.openstreetmap.org/reverse");
  url.search = new URLSearchParams({ format: "jsonv2", addressdetails: "1", zoom: "18", "accept-language": "en", lat: String(lat), lon: String(lng) });
  const response = await fetch(url, { headers: { Accept: "application/json" }, signal });
  if (!response.ok) throw new Error("Area lookup is temporarily unavailable.");
  const data = await response.json();
  const label = areaLabelFromAddress(data.address || {}, data.display_name || "");
  if (!label) throw new Error("The area name could not be identified for this pin.");
  return label;
}


// Photon supports place search-as-you-type. The public Nominatim API is kept
// for one-off reverse lookups only; its public policy forbids autocomplete.
const photonSearchCache = new Map();

export function photonFeatureToPlace(feature) {
  const properties = feature?.properties || {};
  const coordinates = feature?.geometry?.coordinates;
  if (!Array.isArray(coordinates) || coordinates.length < 2) return null;
  const lng = Number(coordinates[0]);
  const lat = Number(coordinates[1]);
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;

  const locality = clean(properties.locality || properties.suburb || properties.district || properties.name || properties.street || properties.postcode);
  const city = clean(properties.city || properties.county || properties.state_district);
  const primary = locality || city || clean(properties.state);
  const secondary = locality && city && !same(locality, city) ? city : "";
  const label = [primary, secondary].filter(Boolean).slice(0, 2).join(", ") || clean(properties.country) || "Selected area";
  const detail = [properties.street && properties.street !== primary ? properties.street : "", properties.postcode, properties.state, properties.country]
    .map(clean).filter(Boolean).filter((value, index, values) => values.indexOf(value) === index).join(" · ");
  return { lat, lng, label, detail, source: "Photon / OpenStreetMap" };
}

/** Search place names with Photon and cache recent queries to reduce public demo traffic. */
export async function searchPlaceSuggestions(query, { signal, near } = {}) {
  const term = clean(query);
  if (term.length < 3) return [];
  const nearKey = Number.isFinite(near?.lat) && Number.isFinite(near?.lng)
    ? `${Number(near.lat).toFixed(2)},${Number(near.lng).toFixed(2)}` : "no-bias";
  const cacheKey = `${term.toLocaleLowerCase()}|${nearKey}`;
  if (photonSearchCache.has(cacheKey)) return photonSearchCache.get(cacheKey);

  const configuredBase = import.meta.env?.VITE_PHOTON_API_URL || "https://photon.komoot.io/api/";
  const url = new URL(configuredBase);
  url.searchParams.set("q", term);
  url.searchParams.set("limit", "7");
  url.searchParams.set("lang", "en");
  url.searchParams.set("countrycode", "IN");
  if (Number.isFinite(near?.lat) && Number.isFinite(near?.lng)) {
    url.searchParams.set("lat", String(near.lat));
    url.searchParams.set("lon", String(near.lng));
    url.searchParams.set("zoom", "12");
    url.searchParams.set("location_bias_scale", "0.25");
  }
  const response = await fetch(url, { headers: { Accept: "application/geo+json, application/json" }, signal });
  if (!response.ok) throw new Error(response.status === 429
    ? "Place search is busy. Please wait a moment and try again."
    : "Place suggestions are temporarily unavailable. You can still move the map pin manually.");
  const data = await response.json();
  const unique = [];
  const seen = new Set();
  for (const place of (data.features || []).map(photonFeatureToPlace).filter(Boolean)) {
    const key = `${place.label.toLocaleLowerCase()}|${place.lat.toFixed(5)}|${place.lng.toFixed(5)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(place);
  }
  const result = unique.slice(0, 7);
  photonSearchCache.set(cacheKey, result);
  if (photonSearchCache.size > 100) photonSearchCache.delete(photonSearchCache.keys().next().value);
  return result;
}
