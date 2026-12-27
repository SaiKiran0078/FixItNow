import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import { useTheme } from "../hooks/hooks.js";
import { api } from "../lib/api.js";
import { timeAgo } from "../lib/format.js";
import { hasAreaName, headerAreaLabel, headerAreaParts, reverseGeocodeArea } from "../lib/location.js";
import Icon from "./Icon.jsx";
import LocationPicker from "./LocationPicker.jsx";

const linkClass = ({ isActive }) => `nav-link ${isActive ? "active" : ""}`;

/** Bell with an unread badge. Polls once a minute while the tab is visible. */
function Bell() {
  const [data, setData] = useState({ notifications: [], unread: 0 });
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const navigate = useNavigate();

  const load = () => api.get("/notifications").then(setData).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(() => { if (document.visibilityState === "visible") load(); }, 60000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  async function toggle() {
    const next = !open;
    setOpen(next);
    if (next) {
      await load();
      if (data.unread) api.post("/notifications/read", {}).then(() => setData((d) => ({ ...d, unread: 0 }))).catch(() => {});
    }
  }
  return (
    <div className="bell" ref={box}>
      <button className="icon-btn" aria-label={`Notifications${data.unread ? `, ${data.unread} unread` : ""}`} aria-expanded={open} aria-haspopup="true" onClick={toggle}>
        <Icon name="bell" size={20} />
        {data.unread > 0 && <span className="dot" aria-hidden="true">{data.unread > 9 ? "9+" : data.unread}</span>}
      </button>
      {open && (
        <div className="bell-panel card" role="region" aria-label="Notifications">
          <div className="row between"><b>Notifications</b></div>
          {data.notifications.length === 0 && <p className="muted small pad">Nothing yet. Booking updates will show up here.</p>}
          <ul className="plain">
            {data.notifications.slice(0, 8).map((n) => (
              <li key={n.id}>
                <button className={`note ${n.read ? "" : "unread"}`} onClick={() => { setOpen(false); navigate("/bookings"); }}>
                  <span className="note-title">{n.title}</span>
                  {n.body && <span className="muted small clamp">{n.body}</span>}
                  <span className="muted tiny">{timeAgo(n.createdAt)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}


export default function Navbar() {
  const { user, logout } = useAuth();
  const { theme, toggle } = useTheme();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [locationOpen, setLocationOpen] = useState(false);
  const [selectedLocation, setSelectedLocation] = useState(() => {
    try { return JSON.parse(localStorage.getItem("fixitnow_location") || "null"); } catch { return null; }
  });
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    let active = true;
    const readLocation = () => {
      try { return JSON.parse(localStorage.getItem("fixitnow_location") || "null"); } catch { return null; }
    };
    const sync = () => setSelectedLocation(readLocation());
    window.addEventListener("storage", sync);
    const saved = readLocation();
    // Repair older saved values such as "Pinned map location" so the header can show an area.
    if (saved && Number.isFinite(saved.lat) && Number.isFinite(saved.lng) && !hasAreaName(saved.label)) {
      reverseGeocodeArea(saved.lat, saved.lng).then((label) => {
        const latest = readLocation();
        if (!active || latest?.lat !== saved.lat || latest?.lng !== saved.lng) return;
        const updated = { ...latest, label, labelUpdatedAt: Date.now() };
        localStorage.setItem("fixitnow_location", JSON.stringify(updated));
        setSelectedLocation(updated);
      }).catch(() => { /* keep the selected coordinates and show a clear fallback */ });
    } else if ((!saved || !Number.isFinite(saved.lat) || !Number.isFinite(saved.lng)) && navigator.geolocation && navigator.permissions?.query) {
      // If permission was already granted earlier, show the area automatically without prompting.
      // First-time visitors still choose explicitly, so the app never triggers an unexpected GPS prompt.
      navigator.permissions.query({ name: "geolocation" }).then((permission) => {
        if (!active || permission.state !== "granted") return;
        navigator.geolocation.getCurrentPosition(async (position) => {
          if (!active) return;
          const current = readLocation();
          if (current && Number.isFinite(current.lat) && Number.isFinite(current.lng)) return;
          const coords = { lat: position.coords.latitude, lng: position.coords.longitude };
          let label = "Area name unavailable";
          try { label = await reverseGeocodeArea(coords.lat, coords.lng); } catch { /* coordinates are still useful */ }
          const latest = readLocation();
          if (!active || (latest && Number.isFinite(latest.lat) && Number.isFinite(latest.lng))) return;
          const detected = { ...coords, label, accuracy: Math.round(position.coords.accuracy), updatedAt: Date.now() };
          localStorage.setItem("fixitnow_location", JSON.stringify(detected));
          setSelectedLocation(detected);
          window.dispatchEvent(new CustomEvent("fixitnow:location-selected", { detail: detected }));
        }, () => {}, { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 });
      }).catch(() => { /* browser does not expose geolocation permission state */ });
    }
    return () => { active = false; window.removeEventListener("storage", sync); };
  }, []);
  function applyLocation(location) {
    setSelectedLocation(location);
    window.dispatchEvent(new CustomEvent("fixitnow:location-selected", { detail: location }));
  }

  const locationLabel = headerAreaLabel(selectedLocation);
  const locationParts = headerAreaParts(selectedLocation);

  return (
    <>
    <header className="navbar no-print">
      <div className="nav-inner">
        <div className="nav-brand-group">
          <Link to="/" className="brand" aria-label="FixItNow home">
            <span className="brand-mark" aria-hidden="true"><Icon name="wrench" size={18} /></span>
            <span>FixIt<em>Now</em></span>
          </Link>
          <button type="button" className="nav-location" onClick={() => setLocationOpen(true)} aria-label={`Change location: ${locationLabel}`} aria-haspopup="dialog">
            <Icon name="map-pin" size={16}/>
            <span className="nav-location-label" aria-live="polite">
              <strong>{locationParts.primary}</strong>
              {locationParts.secondary && <small>{locationParts.secondary}</small>}
            </span>
            <Icon name="chevron-down" size={14}/>
          </button>
        </div>
        <div className="row tight nav-right">
          {user && <Bell />}
          <button className="icon-btn" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}><Icon name={theme === "dark" ? "sun" : "moon"} size={19} /></button>
          <button className="icon-btn nav-toggle" aria-expanded={open} aria-controls="nav-links" aria-label="Menu" onClick={() => setOpen((o) => !o)}><Icon name={open ? "close" : "menu"} size={21} /></button>
        </div>
        <nav id="nav-links" className={`nav-links ${open ? "open" : ""}`} aria-label="Main">
          <NavLink to="/" end className={linkClass}>Find pros</NavLink>
          <NavLink to="/how-it-works" className={linkClass}>How it works</NavLink>
          {!user && <NavLink to="/offer-service" className={linkClass}>List your service</NavLink>}
          {user?.role === "customer" && <NavLink to="/favourites" className={linkClass}>Favourites</NavLink>}
          {user && <NavLink to="/quotes" className={linkClass}>Quotes</NavLink>}
          {user && <NavLink to="/messages" className={linkClass}>Messages</NavLink>}
          {user?.role === "customer" && <NavLink to="/addresses" className={linkClass}>Addresses</NavLink>}
          {user?.role === "customer" && <NavLink to="/disputes" className={linkClass}>Support</NavLink>}
          {user && <NavLink to="/bookings" className={linkClass}>{user.role === "provider" ? "Jobs" : "My bookings"}</NavLink>}
          {user?.role === "provider" && <NavLink to="/earnings" className={linkClass}>Earnings</NavLink>}
          {user?.role === "provider" && <NavLink to="/profile" className={linkClass}>My service</NavLink>}
          {user ? (
            <>
              <NavLink to="/account" className={linkClass}>{user.name.split(" ")[0]}</NavLink>
              <button className="nav-link" onClick={() => { logout(); navigate("/login"); }}>Log out</button>
            </>
          ) : (
            <>
              <NavLink to="/login" className={linkClass}>Log in</NavLink>
              <Link to="/register" className="btn btn-sm">Sign up</Link>
            </>
          )}
        </nav>
      </div>
    </header>
    {locationOpen && createPortal(
      <LocationPicker onClose={() => setLocationOpen(false)} onConfirm={applyLocation} />,
      document.body
    )}
    </>
  );
}
