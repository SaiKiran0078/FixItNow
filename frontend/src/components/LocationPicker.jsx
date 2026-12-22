import { useEffect, useMemo, useRef, useState } from "react";
import { Circle, MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { getMapTileLayers } from "../lib/mapConfig.js";
import Icon from "./Icon.jsx";
import { hasAreaName, reverseGeocodeArea, searchPlaceSuggestions } from "../lib/location.js";

const LAYERS = getMapTileLayers(import.meta.env || {});
const DEFAULT_POINT = { lat: 17.385, lng: 78.4867 };
const STORAGE_KEY = "fixitnow_location";

function readSaved() {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (Number.isFinite(value?.lat) && Number.isFinite(value?.lng)) return value;
  } catch { /* ignore invalid saved location */ }
  return null;
}

const pinIcon = L.divIcon({ className: "location-picker-pin", html: '<span class="location-picker-pin-core"></span>', iconSize: [28, 38], iconAnchor: [14, 34] });

function MapClick({ onPick }) {
  useMapEvents({ click(event) { onPick({ lat: event.latlng.lat, lng: event.latlng.lng }); } });
  return null;
}

function Recenter({ point }) {
  const map = useMap();
  useEffect(() => { map.setView([point.lat, point.lng], Math.max(map.getZoom(), 16), { animate: true }); }, [point.lat, point.lng, map]);
  return null;
}

function InvalidateMapSize() {
  const map = useMap();
  useEffect(() => {
    let secondFrame;
    const firstFrame = requestAnimationFrame(() => {
      map.invalidateSize({ pan: false });
      secondFrame = requestAnimationFrame(() => map.invalidateSize({ pan: false }));
    });
    const observer = typeof ResizeObserver !== "undefined"
      ? new ResizeObserver(() => map.invalidateSize({ pan: false }))
      : null;
    if (observer) observer.observe(map.getContainer());
    return () => {
      cancelAnimationFrame(firstFrame);
      if (secondFrame) cancelAnimationFrame(secondFrame);
      observer?.disconnect();
    };
  }, [map]);
  return null;
}

export default function LocationPicker({ onClose, onConfirm }) {
  const saved = useMemo(readSaved, []);
  const [point, setPoint] = useState(saved ? { lat: saved.lat, lng: saved.lng } : DEFAULT_POINT);
  const [label, setLabel] = useState(saved?.label || "Hyderabad, Telangana");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [suggestionsOpen, setSuggestionsOpen] = useState(false);
  const [searchBusy, setSearchBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [accuracy, setAccuracy] = useState(saved?.accuracy || null);
  const [tileLayer, setTileLayer] = useState(0);
  const searchAbort = useRef(null);
  const lastSearchStarted = useRef(0);
  const lastSearchTerm = useRef("");

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKey);
      searchAbort.current?.abort();
    };
  }, [onClose]);

  async function loadSuggestions(searchTerm) {
    const term = searchTerm.trim();
    if (term.length < 3) { setResults([]); setSuggestionsOpen(false); return; }
    if (lastSearchTerm.current === term) return;
    searchAbort.current?.abort();
    const controller = new AbortController();
    searchAbort.current = controller;
    lastSearchTerm.current = term;
    setSearchBusy(true);
    setError("");
    setSuggestionsOpen(true);
    try {
      // Keep requests from this picker at least 1.1s apart; results are also cached.
      const wait = Math.max(0, 1100 - (Date.now() - lastSearchStarted.current));
      if (wait) await new Promise((resolve, reject) => {
        const timer = setTimeout(resolve, wait);
        controller.signal.addEventListener("abort", () => {
          clearTimeout(timer);
          reject(new DOMException("Search cancelled", "AbortError"));
        }, { once: true });
      });
      if (controller.signal.aborted) return;
      lastSearchStarted.current = Date.now();
      const places = await searchPlaceSuggestions(term, { signal: controller.signal, near: point });
      if (!controller.signal.aborted) {
        setResults(places);
        if (!places.length) setError("No matching areas found. Try a suburb, landmark, street or PIN code.");
      }
    } catch (err) {
      if (err.name !== "AbortError" && !controller.signal.aborted) {
        setResults([]);
        setError(err.message || "Could not search for that location.");
      }
    } finally {
      if (!controller.signal.aborted) setSearchBusy(false);
    }
  }

  useEffect(() => {
    if (query.trim().length < 3) {
      searchAbort.current?.abort();
      lastSearchTerm.current = "";
      setResults([]);
      setSearchBusy(false);
      return undefined;
    }
    const timer = setTimeout(() => { loadSuggestions(query); }, 650);
    return () => clearTimeout(timer);
  // Search only depends on text; the current point is read when the request starts.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  function searchAddress(event) {
    event?.preventDefault();
    setSuggestionsOpen(true);
    loadSuggestions(query);
  }

  function useDeviceLocation() {
    searchAbort.current?.abort();
    setSearchBusy(false);
    setBusy(true); setError("");
    if (!navigator.geolocation) { setBusy(false); setError("This browser does not provide location access. Search or move the pin manually."); return; }
    navigator.geolocation.getCurrentPosition((position) => {
      const next = { lat: position.coords.latitude, lng: position.coords.longitude };
      setPoint(next); setAccuracy(Math.round(position.coords.accuracy)); setLabel("Ready to identify nearby area"); setResults([]); setSuggestionsOpen(false); setQuery(""); setBusy(false);
    }, (geoError) => {
      setBusy(false);
      const message = geoError.code === 1 ? "Location permission was denied. Allow it in your browser settings or pin the place manually." : geoError.code === 3 ? "Location request timed out. Try again outdoors or move the pin manually." : "Your device could not determine its location. Search or move the pin manually.";
      setError(message);
    }, { enableHighAccuracy: true, timeout: 25000, maximumAge: 0 });
  }

  async function confirmPoint() {
    setBusy(true); setError("");
    let resolvedLabel = label;
    try {
      // Public Nominatim asks clients to stay below one request per second.
      await new Promise((resolve) => setTimeout(resolve, 1100));
      resolvedLabel = await reverseGeocodeArea(point.lat, point.lng);
    } catch {
      // A searched result may already have a good locality label. Never save generic GPS/pin text as an area.
      if (!hasAreaName(resolvedLabel)) resolvedLabel = "Area name unavailable";
    }
    const selected = { ...point, label: resolvedLabel || "Area name unavailable", accuracy, updatedAt: Date.now() };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(selected));
    onConfirm(selected);
    setBusy(false);
    onClose();
  }

  function chooseResult(result) {
    searchAbort.current?.abort();
    setSearchBusy(false);
    lastSearchTerm.current = result.label;
    setPoint({ lat: result.lat, lng: result.lng });
    setLabel(result.label);
    setResults([]);
    setSuggestionsOpen(false);
    setQuery(result.label);
    setAccuracy(null);
    setError("");
  }

  return (
    <div className="location-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="location-modal" role="dialog" aria-modal="true" aria-labelledby="location-picker-title">
        <header className="location-modal-header">
          <div><span className="location-modal-kicker">YOUR SERVICE AREA</span><h2 id="location-picker-title">Set your location</h2><p>Search an address or move the pin to the exact place you want to use.</p></div>
          <button type="button" className="icon-btn" aria-label="Close location picker" onClick={onClose}><Icon name="close" size={20}/></button>
        </header>
        <form className="location-search-form" onSubmit={searchAddress}>
          <Icon name="search" size={17}/><input value={query} autoComplete="off" onFocus={() => query.trim().length >= 3 && setSuggestionsOpen(true)} onChange={(event) => { searchAbort.current?.abort(); setSearchBusy(false); setResults([]); setQuery(event.target.value); setSuggestionsOpen(true); setError(""); lastSearchTerm.current = ""; }} placeholder="Search area, street, landmark or PIN code" aria-label="Search address" aria-autocomplete="list" aria-controls="location-search-results"/><button type="submit" disabled={searchBusy || !query.trim()}>{searchBusy ? "Searching…" : "Search"}</button>
        </form>
        {suggestionsOpen && query.trim().length >= 3 && <div id="location-search-results" className="location-search-results" role="listbox" aria-label="Matching places">{results.map((result, index) => <button type="button" role="option" aria-selected="false" key={`${result.lat}-${result.lng}-${index}`} onClick={() => chooseResult(result)}><Icon name="map-pin" size={15}/><span><strong>{result.label}</strong>{result.detail && <small>{result.detail}</small>}</span></button>)}{searchBusy && <div className="location-search-status">Finding matching places…</div>}{error && <div className="location-search-status location-search-status-error">{error}</div>}{!searchBusy && !results.length && !error && <div className="location-search-status">Type at least 3 characters to find nearby areas.</div>}</div>}
        <div className="location-map-tools"><span><Icon name="move" size={14}/> Tap map or drag the pin to adjust</span><button type="button" onClick={useDeviceLocation} disabled={busy}><Icon name="locate-fixed" size={15}/> Use device GPS</button></div>
        <p className="location-search-attribution">Place suggestions by Photon · © OpenStreetMap contributors</p>
        <div className="location-picker-map">
          <MapContainer center={[point.lat, point.lng]} zoom={16} scrollWheelZoom className="location-map" zoomControl>
            <InvalidateMapSize />
            <TileLayer url={LAYERS[tileLayer]?.url || LAYERS[0].url} attribution={LAYERS[tileLayer]?.attribution || LAYERS[0].attribution} eventHandlers={{ tileerror: () => setTileLayer((value) => Math.min(value + 1, LAYERS.length - 1)) }} />
            <MapClick onPick={(next) => { setPoint(next); setAccuracy(null); setLabel("Ready to identify nearby area"); setSuggestionsOpen(false); }}/>
            <Recenter point={point}/>
            <Marker position={[point.lat, point.lng]} icon={pinIcon} draggable eventHandlers={{ dragend(event) { const next = event.target.getLatLng(); setPoint({ lat: next.lat, lng: next.lng }); setAccuracy(null); setLabel("Ready to identify nearby area"); setSuggestionsOpen(false); } }}/>
            {accuracy && <Circle center={[point.lat, point.lng]} radius={accuracy} pathOptions={{ color: "#635bdf", fillColor: "#635bdf", fillOpacity: .12, weight: 1 }}/>}
          </MapContainer>
        </div>
        <div className="location-selected-row"><span className="location-selected-icon"><Icon name="map-pin" size={17}/></span><div><strong>{hasAreaName(label) ? label : "Area will be identified when you confirm"}</strong><small>{point.lat.toFixed(6)}, {point.lng.toFixed(6)}{accuracy ? ` · GPS accuracy ±${accuracy} m` : " · Manually selected pin"}</small></div></div>
        {error && <p className="location-picker-error" role="alert">{error}</p>}
        <footer className="location-modal-footer"><span>Map pin coordinates are used for distance-based search.</span><div><button type="button" className="btn btn-outline" onClick={onClose}>Cancel</button><button type="button" className="btn btn-accent" onClick={confirmPoint} disabled={busy}>Use this location</button></div></footer>
      </section>
    </div>
  );
}
