import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CircleMarker, MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import { initials, money } from "../lib/format.js";
import { getMapTileLayers } from "../lib/mapConfig.js";

const TILE_LAYERS = getMapTileLayers(import.meta.env || {});
const INDIA_CENTER = [22.9734, 78.6569];
const hasCoordinate = (value) => value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
export const validMapPoint = (point) => hasCoordinate(point?.lat) && hasCoordinate(point?.lng)
  && Number(point.lat) >= -90 && Number(point.lat) <= 90
  && Number(point.lng) >= -180 && Number(point.lng) <= 180;

function safeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function providerIcon(provider, active) {
  const name = safeText(initials(provider.name));
  const price = safeText(money(provider.hourlyRateMinor));
  return L.divIcon({
    className: "fixitnow-provider-marker",
    html: `<span class="provider-marker ${active ? "is-active" : ""}"><span class="provider-marker-avatar">${name}</span><span class="provider-marker-price">${price}/hr</span></span>`,
    iconSize: [106, 42],
    iconAnchor: [18, 39],
    popupAnchor: [28, -34],
  });
}

function FitMap({ providers, origin, focus, focusZoom = 13 }) {
  const map = useMap();
  const points = providers.filter(validMapPoint).map((provider) => [Number(provider.lat), Number(provider.lng)]);
  if (validMapPoint(origin)) points.push([Number(origin.lat), Number(origin.lng)]);
  const pointKey = points.map(([lat, lng]) => `${lat.toFixed(5)},${lng.toFixed(5)}`).join("|");
  const focusKey = validMapPoint(focus) ? `${focus.lat},${focus.lng}` : "india";
  useEffect(() => {
    // An explicitly selected customer location always wins over provider fitBounds.
    // Otherwise selecting an area could immediately zoom back out to distant provider pins.
    if (validMapPoint(focus)) map.setView([Number(focus.lat), Number(focus.lng)], focusZoom, { animate: true });
    else if (validMapPoint(origin)) map.setView([Number(origin.lat), Number(origin.lng)], 13, { animate: true });
    else if (points.length > 1) map.fitBounds(points, { padding: [42, 42], maxZoom: 14 });
    else if (points.length === 1) map.setView(points[0], 12, { animate: true });
    else map.setView(INDIA_CENTER, 5);
  // Coordinates are normalised into a stable key to avoid fitting on every render.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pointKey, focusKey, focusZoom, map]);
  return null;
}

function MapResizeObserver() {
  const map = useMap();
  useEffect(() => {
    if (typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(() => map.invalidateSize({ pan: false }));
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}

export default function MapView({ providers = [], origin, focus, focusZoom = 13, activeId, onSelectProvider }) {
  const [layerIndex, setLayerIndex] = useState(0);
  const [tilesUnavailable, setTilesUnavailable] = useState(false);
  const tileErrors = useRef(0);
  const currentLayer = TILE_LAYERS[layerIndex];
  const mappedProviders = providers.filter(validMapPoint);
  const unmappedCount = Math.max(0, providers.length - mappedProviders.length);

  function handleTileError() {
    tileErrors.current += 1;
    // Do not switch on a single missing tile; switch after repeated errors.
    if (tileErrors.current >= 3) {
      if (layerIndex < TILE_LAYERS.length - 1) {
        tileErrors.current = 0;
        setLayerIndex((index) => Math.min(index + 1, TILE_LAYERS.length - 1));
      } else {
        setTilesUnavailable(true);
      }
    }
  }

  return (
    <div className={`map-shell ${tilesUnavailable ? "map-shell-unavailable" : ""}`}>
      <MapContainer
        center={validMapPoint(origin) ? [Number(origin.lat), Number(origin.lng)] : (validMapPoint(focus) ? [Number(focus.lat), Number(focus.lng)] : INDIA_CENTER)}
        zoom={validMapPoint(origin) ? 12 : (validMapPoint(focus) ? 11 : 5)}
        className="map map--night"
        scrollWheelZoom={false}
        zoomControl
        aria-label="Map of professional service locations"
      >
        {!tilesUnavailable && currentLayer && (
          <TileLayer
            key={currentLayer.url}
            attribution={currentLayer.attribution}
            url={currentLayer.url}
            eventHandlers={{ tileerror: handleTileError }}
            maxZoom={19}
            updateWhenIdle
            keepBuffer={2}
          />
        )}
        <FitMap providers={mappedProviders} origin={validMapPoint(origin) ? origin : null} focus={focus} focusZoom={focusZoom} />
        <MapResizeObserver />
        {validMapPoint(origin) && (
          <CircleMarker
            center={[Number(origin.lat), Number(origin.lng)]}
            radius={9}
            pathOptions={{ color: "#ffffff", weight: 3, fillColor: "#6f63ff", fillOpacity: 1 }}
          >
            <Popup>You are here. Search results use this location and your selected radius.</Popup>
          </CircleMarker>
        )}
        {mappedProviders.map((provider) => (
          <Marker
            key={provider.id}
            position={[Number(provider.lat), Number(provider.lng)]}
            icon={providerIcon(provider, provider.id === activeId)}
            zIndexOffset={provider.id === activeId ? 1200 : 0}
            eventHandlers={{ click: () => onSelectProvider?.(provider.id) }}
          >
            <Popup>
              <div className="map-popup">
                <strong>{provider.name}</strong>
                <span>{provider.category?.name || "Home service"} · {money(provider.hourlyRateMinor)}/hr</span>
                {provider.rating != null && <span>★ {provider.rating} ({provider.reviewCount || 0} reviews)</span>}
                <Link to={`/providers/${provider.id}`}>View profile &amp; book →</Link>
              </div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
      {mappedProviders.length === 0 && !tilesUnavailable && (
        <div className="map-no-pins" aria-live="polite">
          <span className="map-no-pins-icon">⌖</span>
          <strong>No pinned professionals in this result</strong>
          <span>Provider pins appear when professionals publish their service coordinates. You can still browse the full list.</span>
        </div>
      )}
      {tilesUnavailable && (
        <div className="map-unavailable-panel" role="status" aria-live="polite">
          <span className="map-unavailable-mark" aria-hidden="true">⌖</span>
          <strong>Map imagery could not be loaded</strong>
          <p>Your provider results are still available. Check your network connection and try the map again.</p>
          <button type="button" onClick={() => { tileErrors.current = 0; setLayerIndex(0); setTilesUnavailable(false); }}>Retry map</button>
        </div>
      )}
      <div className="map-caption">
        <span>{mappedProviders.length} mapped · {unmappedCount} without map pins</span>
        <span>{tilesUnavailable ? "Map unavailable" : currentLayer?.label || "Map"}</span>
      </div>
    </div>
  );
}
