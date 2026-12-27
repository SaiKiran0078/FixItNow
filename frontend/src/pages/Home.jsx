import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import MapView, { validMapPoint } from "../components/MapView.jsx";
import ProviderCard from "../components/ProviderCard.jsx";
import Icon from "../components/Icon.jsx";
import DownloadApp from "../components/DownloadApp.jsx";
import { ProviderCardSkeleton } from "../components/Skeleton.jsx";
import { ErrorState } from "../components/States.jsx";
import { useDebounce, useGet, useTitle } from "../hooks/hooks.js";
import { CITIES, pluralize } from "../lib/format.js";
import { BOOKING_JOURNEY, HOW_STEPS } from "../lib/howItWorks.js";

const RATE_CAPS = [["", "Any price"], ["300", "Up to ₹300/hr"], ["500", "Up to ₹500/hr"], ["800", "Up to ₹800/hr"]];
const SORTS = [["distance", "Nearest first"], ["rating", "Top rated"], ["price", "Lowest price"], ["price_desc", "Highest price"], ["experience", "Most experienced"], ["jobs", "Most jobs done"]];
const RADII = [5, 10, 25, 50, 100];
const QUICK_TASKS = [
  ["Tap leaking", "Plumber"], ["AC not cooling", "AC Repair"], ["Deep home clean", "Home Cleaning"],
  ["Switch or wiring issue", "Electrician"], ["Furniture repair", "Carpenter"], ["Pest treatment", "Pest Control"],
  ["Washing machine not working", "Washing Machine Repair"], ["Fridge not cooling", "Refrigerator Repair"],
  ["RO purifier service", "RO & Water Purifier"], ["Door lock repair", "Locksmith"],
  ["Small home repairs", "Handyman & Odd Jobs"], ["Garden maintenance", "Gardening & Landscaping"],
  ["Packers and movers", "Movers & Packers"], ["CCTV installation", "CCTV & Smart Home"],
  ["Inverter or solar service", "Solar & Inverter"], ["Appliance repair", "Appliance Repair"],
];
const BENEFITS = [
  ["calendar", "Availability you can see", "Check working hours and choose a booking slot that suits your schedule."],
  ["shield", "Clear provider details", "Compare service information, experience, reviews and hourly rates."],
  ["receipt", "Booking to invoice", "Keep booking updates and itemised invoices together in your account."],
];
const numberOf = (value) => Number.isFinite(Number(value)) ? Number(value) : 0;
function hasSavedLocation() {
  try {
    const saved = JSON.parse(localStorage.getItem("fixitnow_location") || "null");
    return Number.isFinite(saved?.lat) && Number.isFinite(saved?.lng);
  } catch { return false; }
}

export default function Home() {
  useTitle("");
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const category = params.get("category") || "";
  const cityName = params.get("city") || (hasSavedLocation() ? "me" : CITIES[0].name);
  const sort = params.get("sort") || "rating";
  const minRating = params.get("minRating") || "";
  const maxRate = params.get("maxRate") || "";
  const radiusKm = params.get("radiusKm") || "25";
  const urlQuery = params.get("q") || "";
  const [geo, setGeo] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem("fixitnow_location") || "null");
      return Number.isFinite(saved?.lat) && Number.isFinite(saved?.lng) ? { lat: saved.lat, lng: saved.lng, accuracy: saved.accuracy } : null;
    } catch { return null; }
  });
  const [geoError, setGeoError] = useState("");
  const [localityText, setLocalityText] = useState(cityName === "me" ? "" : cityName);
  const [queryText, setQueryText] = useState(urlQuery);
  const [hoverId, setHoverId] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [showAllServices, setShowAllServices] = useState(false);
  const [audience, setAudience] = useState("customer");
  const [mobileView, setMobileView] = useState("map");
  const [recentSearches, setRecentSearches] = useState(() => {
    try { return JSON.parse(localStorage.getItem("fixitnow_recent_searches") || "[]").slice(0, 4); }
    catch { return []; }
  });
  const debounced = useDebounce(queryText.trim(), 350);
  const cityFocus = useMemo(() => CITIES.find((city) => city.name === cityName) || null, [cityName]);
  const origin = useMemo(() => (cityName === "me" && geo
    ? { name: "your location", ...geo }
    : { name: cityName === "me" ? "location not shared" : cityName }), [cityName, geo]);

  function setParam(key, value) {
    const next = new URLSearchParams(params);
    if (value !== undefined && value !== null && String(value) !== "") next.set(key, String(value));
    else next.delete(key);
    setParams(next, { replace: true });
  }

  // A saved city=me URL means the visitor previously requested location-based search.
  // Re-request browser permission on reload so the page does not silently show all cities.
  useEffect(() => {
    if (cityName !== "me" || geo) return undefined;
    if (!navigator.geolocation) {
      setGeoError("Location is not available in this browser. Choose a city to search nearby professionals.");
      return undefined;
    }
    let active = true;
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (!active) return;
        setGeo({ lat: position.coords.latitude, lng: position.coords.longitude });
        setGeoError("");
      },
      () => { if (active) setGeoError("Location permission was unavailable. Choose a city or allow location access to see nearby results."); },
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 },
    );
    return () => { active = false; };
  }, [cityName, geo]);

  useEffect(() => {
    setLocalityText(cityName === "me" ? "" : cityName);
  }, [cityName]);

  useEffect(() => {
    const onLocationSelected = (event) => {
      const point = event.detail;
      if (!point || !Number.isFinite(point.lat) || !Number.isFinite(point.lng)) return;
      setGeo({ lat: point.lat, lng: point.lng, accuracy: point.accuracy || null });
      setGeoError("");
      setSelectedId(null);
      const next = new URLSearchParams(window.location.search);
      next.set("city", "me");
      setParams(next, { replace: true });
    };
    window.addEventListener("fixitnow:location-selected", onLocationSelected);
    return () => window.removeEventListener("fixitnow:location-selected", onLocationSelected);
  }, [setParams]);

  useEffect(() => {
    if (debounced === urlQuery) return;
    const next = new URLSearchParams(params);
    if (debounced) next.set("q", debounced); else next.delete("q");
    setParams(next, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);

  const cats = useGet("/categories");
  const search = useGet("/providers", {
    ...(cityName === "me" && geo ? { lat: geo.lat, lng: geo.lng, radiusKm: numberOf(radiusKm) } : {}),
    city: cityName !== "me" ? cityName : "",
    sort: cityName === "me" && geo ? sort : (sort === "distance" ? "rating" : sort),
    category, minRating, maxRate, q: urlQuery,
  });
  const providers = search.data?.providers || [];
  const categories = cats.data?.categories || [];
  const activeCategory = categories.find((item) => item.slug === category);
  const total = search.data?.total ?? 0;
  const mappedCount = providers.filter(validMapPoint).length;
  const filtersActive = Boolean(category || minRating || maxRate || urlQuery);
  const first = !search.data && search.loading;
  const activeProviderId = hoverId || selectedId;
  const visibleProviders = showAll ? providers : providers.slice(0, 3);

  function chooseCity(value) {
    setGeoError("");
    if (value !== "me") {
      setGeo(null);
      setSelectedId(null);
      return setParam("city", value);
    }
    if (!navigator.geolocation) {
      setGeoError("Your browser does not support location. Choose a city instead.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setGeo({ lat: position.coords.latitude, lng: position.coords.longitude });
        setSelectedId(null);
        setParam("city", "me");
        setGeoError("");
      },
      () => setGeoError("Could not access your location. Allow location permission or choose a city instead."),
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 },
    );
  }

  function applyLocality(event) {
    event?.preventDefault();
    const clean = localityText.trim();
    if (!clean) return;
    setGeo(null);
    setSelectedId(null);
    setParam("city", clean);
  }

  function submitSearch(value = queryText) {
    const clean = value.trim();
    setQueryText(clean);
    setParam("q", clean);
    setShowSuggestions(false);
    if (clean) {
      const next = [clean, ...recentSearches.filter((item) => item.toLowerCase() !== clean.toLowerCase())].slice(0, 4);
      setRecentSearches(next);
      try { localStorage.setItem("fixitnow_recent_searches", JSON.stringify(next)); } catch { /* storage is optional */ }
    }
    document.getElementById("professionals")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function clearFilters() {
    setQueryText("");
    setLocalityText(cityName === "me" ? "" : cityName);
    const next = new URLSearchParams();
    if (cityName && cityName !== CITIES[0].name) next.set("city", cityName);
    setParams(next, { replace: true });
    setShowAll(false);
  }

  function selectProviderOnMap(providerId) {
    setSelectedId(providerId);
    setShowAll(true);
    setMobileView("list");
    window.requestAnimationFrame(() => document.getElementById(`provider-${providerId}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  }

  return (
    <>
      <section className="market-hero">
        <div className="market-hero-copy">
          <div className="hero-kicker"><span className="kicker-dot" /> HOME SERVICES, MADE SIMPLE</div>
          <h1>Good help makes<br /><span>home feel better.</span></h1>
          <p className="market-lead">Find local professionals for the jobs that keep your home running. Compare details, check availability and book with confidence.</p>
          <form className="market-search" role="search" onSubmit={(event) => { event.preventDefault(); submitSearch(); }}>
            <label className="sr-only" htmlFor="q">What service do you need?</label>
            <div className="market-query"><Icon name="search" size={19} /><input id="q" type="search" autoComplete="off" placeholder="Try “tap leaking” or “AC not cooling”" value={queryText} onFocus={() => setShowSuggestions(true)} onChange={(event) => setQueryText(event.target.value)} /></div>
            <label className="sr-only" htmlFor="city">Choose city or use your location</label>
            <div className="market-city"><Icon name="map-pin" size={18} /><select id="city" value={cityName} onChange={(event) => chooseCity(event.target.value)}>
              {CITIES.map((city) => <option key={city.name} value={city.name}>{city.name}</option>)}
              <option value="me">Use my location</option>
            </select></div>
            <button className="btn btn-accent btn-lg"><Icon name="search" size={17} /> Find services</button>
            {showSuggestions && (queryText || recentSearches.length > 0) && <div className="search-suggestions">
              <div className="suggestion-head"><span>{queryText ? "QUICK MATCHES" : "RECENT SEARCHES"}</span><button type="button" onClick={() => setShowSuggestions(false)}>Close</button></div>
              {(queryText ? QUICK_TASKS.filter(([label, categoryName]) => `${label} ${categoryName}`.toLowerCase().includes(queryText.toLowerCase())).slice(0, 4).map(([label]) => label) : recentSearches).map((item) => <button type="button" className="suggestion-item" key={item} onClick={() => submitSearch(item)}><Icon name="search" size={15} />{item}<Icon name="arrow-up-right" size={14} /></button>)}
              {queryText && QUICK_TASKS.filter(([label, categoryName]) => `${label} ${categoryName}`.toLowerCase().includes(queryText.toLowerCase())).length === 0 && <p className="suggestion-empty">Press Find services to search provider descriptions.</p>}
            </div>}
          </form>
          <div className="quick-task-row"><span className="quick-task-label">COMMON FIXES</span>{QUICK_TASKS.slice(0, 4).map(([label]) => <button type="button" key={label} onClick={() => submitSearch(label)}>{label}<span>↗</span></button>)}</div>
          {geoError && <p className="alert error hero-location-error" role="status">{geoError}</p>}
          <div className="hero-assurances"><span><Icon name="check-circle" size={15} /> Compare local pros</span><span><Icon name="calendar-check" size={15} /> Choose your time</span><span><Icon name="receipt" size={15} /> Booking updates</span></div>
          <div className="hero-quote-cta"><Link to={user ? "/quotes" : "/login"} className="btn btn-outline btn-sm"><Icon name="clipboard-list" size={15}/> Request a quote with photos</Link><span>Ideal for repairs that need an inspection or custom estimate.</span></div>
        </div>
        <aside className="hero-spotlight" aria-label="FixItNow booking benefits">
          <div className="spotlight-topline"><span className="spotlight-pulse" /> HOW A BOOKING MOVES</div>
          <p className="spotlight-title">From request<br />to <em>sorted.</em></p>
          <ol className="journey">
            {BOOKING_JOURNEY.map(([title, text], index) => <li key={title} style={{ "--i": index }}><span className="journey-dot">{index + 1}</span><div><strong>{title}</strong><small>{text}</small></div></li>)}
          </ol>
          <Link className="journey-link" to="/how-it-works">See how it works <Icon name="arrow-right" size={14} /></Link>
        </aside>
      </section>

      <section className="discovery-section" id="services">
        <div className="section-heading"><div><p className="eyebrow">EXPLORE HOME SERVICES</p><h2>What can we help with?</h2><p className="muted">Choose a service to see professionals who can help.</p></div><span className="section-aside">{categories.length || "—"} service categories</span></div>
        <div className="service-grid" role="group" aria-label="Service categories">
          <button className={`service-tile ${category === "" ? "selected" : ""}`} aria-pressed={category === ""} onClick={() => { setParam("category", ""); document.getElementById("professionals")?.scrollIntoView({ behavior: "smooth" }); }}><span className="service-icon all-icon">✦</span><b>All services</b><small>Explore everything</small></button>
          {cats.loading && !categories.length && [0, 1, 2, 3].map((index) => <div key={index} className="skeleton service-skeleton" aria-hidden="true" />)}
          {(showAllServices ? categories : categories.slice(0, 8)).map((item, index) => <button key={item.slug} className={`service-tile tone-${index % 6} ${category === item.slug ? "selected" : ""}`} aria-pressed={category === item.slug} onClick={() => { setParam("category", item.slug); document.getElementById("professionals")?.scrollIntoView({ behavior: "smooth" }); }}><span className="service-icon">{item.icon || "✦"}</span><b>{item.name}</b><small>View professionals <Icon name="arrow-up-right" size={12}/></small></button>)}
        </div>
        {categories.length > 8 && <div className="service-expand-row"><span>{categories.length} services to explore</span><button type="button" className="btn btn-outline btn-sm" onClick={() => setShowAllServices((value) => !value)}>{showAllServices ? "Show fewer" : `View all services`} <Icon name={showAllServices ? "chevron-up" : "arrow-right"} size={14}/></button></div>}
      </section>

      <section className="marketplace-section" id="professionals" aria-labelledby="professionals-heading">
        <div className="market-dashboard" data-mobile-view={mobileView}>
          <div className="professional-pane">
            <div className="professional-pane-heading">
              <div>
                <p className="eyebrow">{cityName === "me" && geo ? "LOCAL PROFESSIONALS NEAR YOU" : `LOCAL PROFESSIONALS · ${origin.name.toUpperCase()}`}</p>
                <h2 id="professionals-heading">{first ? "Finding professionals…" : `${total} ${total === 1 ? "professional" : "professionals"} found`}</h2>
                <p className="muted pane-subtitle">{activeCategory ? `${activeCategory.name} specialists` : "Compare profiles, reviews and hourly rates."}</p>
              </div>
              {search.loading && search.data && <span className="spinner" role="status" aria-label="Updating results" />}
            </div>

            <div className="dashboard-filter-row">
              <label><span>Sort by</span><select aria-label="Sort professionals" value={cityName === "me" && geo ? sort : (sort === "distance" ? "rating" : sort)} onChange={(event) => setParam("sort", event.target.value)}>{SORTS.map(([value, label]) => <option key={value} value={value} disabled={value === "distance" && !(cityName === "me" && geo)}>{value === "distance" && !(cityName === "me" && geo) ? "Nearest (use location)" : label}</option>)}</select></label>
              <label><span>Rating</span><select aria-label="Minimum rating" value={minRating} onChange={(event) => setParam("minRating", event.target.value)}><option value="">Any rating</option><option value="4">4★ &amp; up</option><option value="4.5">4.5★ &amp; up</option></select></label>
              <label><span>Price</span><select aria-label="Maximum hourly price" value={maxRate} onChange={(event) => setParam("maxRate", event.target.value)}>{RATE_CAPS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            </div>
            {cityName === "me" && geo && <label className="radius-control"><span>Search radius</span><select aria-label="Search radius" value={radiusKm} onChange={(event) => setParam("radiusKm", event.target.value)}>{RADII.map((radius) => <option key={radius} value={radius}>{radius} km</option>)}</select></label>}
            <form className="locality-search" onSubmit={applyLocality}>
              <Icon name="map-pin" size={16} />
              <label className="sr-only" htmlFor="locality-search-input">Search a city or locality</label>
              <input id="locality-search-input" list="fixitnow-cities" placeholder="Enter a city or locality" value={localityText} onChange={(event) => setLocalityText(event.target.value)} />
              <datalist id="fixitnow-cities">{CITIES.map((city) => <option key={city.name} value={city.name} />)}</datalist>
              <button type="submit" disabled={!localityText.trim()}>Go</button>
            </form>
            <div className="provider-list" aria-live="polite" aria-busy={search.loading}>
              {first && [0, 1, 2].map((index) => <ProviderCardSkeleton key={index} />)}
              {search.error && !search.loading && <ErrorState message={search.error} onRetry={search.reload} />}
              {search.data && !search.error && providers.length === 0 && !search.loading && <div className="dashboard-empty"><span className="dashboard-empty-icon"><Icon name="search" size={22} /></span><h3>No matching professionals yet</h3><p>Try a wider search, another service or a different location. You can also clear filters.</p>{filtersActive && <button className="btn btn-outline btn-sm" onClick={clearFilters}>Clear filters</button>}</div>}
              <div className={search.loading && search.data ? "dim" : ""}>{visibleProviders.map((provider, index) => <ProviderCard key={provider.id} provider={provider} index={index} active={activeProviderId === provider.id} onHover={setHoverId} />)}</div>
            </div>
            {providers.length > 3 && <button type="button" className="view-all-providers" onClick={() => setShowAll((value) => !value)}>{showAll ? "Show fewer professionals" : `View all ${providers.length} professionals`} <Icon name={showAll ? "chevron-up" : "arrow-right"} size={15} /></button>}
            <div className="pane-footnote"><span><Icon name="map-pin" size={13} /> {mappedCount} shown on map</span><span>{search.data?.sort === "distance" ? "Sorted by distance" : "Provider service locations"}</span></div>
          </div>

          <div className="map-pane">
            <div className="map-pane-top">
              <div className="map-category-scroll" role="group" aria-label="Filter map by service category">
                <button type="button" className={!category ? "active" : ""} aria-pressed={!category} onClick={() => setParam("category", "")}>All</button>
                {categories.map((item) => <button type="button" key={item.slug} className={category === item.slug ? "active" : ""} aria-pressed={category === item.slug} onClick={() => setParam("category", item.slug)}>{item.name}</button>)}
              </div>
              <button type="button" className="map-location-action" onClick={() => chooseCity("me")} title="Use your current location"><Icon name="locate-fixed" size={15} /><span>My location</span></button>
            </div>
            <MapView
              providers={providers}
              origin={cityName === "me" && geo ? { ...geo, name: "your location" } : null}
              focus={cityName === "me" && validMapPoint(origin) ? origin : cityFocus}
              focusZoom={cityName === "me" && validMapPoint(origin) ? 14 : 11}
              activeId={activeProviderId}
              onSelectProvider={selectProviderOnMap}
            />
            <div className="map-pane-note"><span><i /> Service profile locations</span><span>Exact location sharing is controlled by each professional.</span></div>
          </div>

          <div className="mobile-dashboard-switch" role="group" aria-label="Switch between map and professional list">
            <button type="button" className={mobileView === "map" ? "active" : ""} aria-pressed={mobileView === "map"} onClick={() => setMobileView("map")}><Icon name="map" size={16} /> Map</button>
            <button type="button" className={mobileView === "list" ? "active" : ""} aria-pressed={mobileView === "list"} onClick={() => setMobileView("list")}><Icon name="list" size={16} /> Professionals <span>{search.data?.total ?? "—"}</span></button>
          </div>
        </div>
      </section>

      <section className="market-benefits" aria-label="How FixItNow helps">
        {BENEFITS.map(([icon, title, description]) => <article className="benefit-item" key={title}><span className="benefit-icon"><Icon name={icon} size={21} /></span><div><h3>{title}</h3><p>{description}</p></div></article>)}
      </section>

      <section className="how market-how" id="how-it-works">
        <div className="section-heading how-heading"><div><p className="eyebrow">A CLEARER WAY TO BOOK</p><h2>From search to sorted<span className="heading-period">.</span></h2><p className="muted">A simpler way to find the right help, book with confidence and stay informed.</p></div><span className="how-heading-note">YOUR BOOKING, MADE SIMPLE</span></div>
        <div className="audience-switch" role="group" aria-label="Show steps for">
          {[["customer", "I need a service"], ["provider", "I offer a service"]].map(([value, label]) => <button key={value} type="button" aria-pressed={audience === value} onClick={() => setAudience(value)}>{label}</button>)}
        </div>
        <ol className="how-grid">{HOW_STEPS[audience].map(({ title, text, tip, icon }, index) => <li key={title} className="card how-step"><div className="how-step-top"><span className="how-step-number">0{index + 1}</span><span className="how-step-line" /><span className="how-step-icon"><Icon name={icon} size={17} /></span></div><h3>{title}</h3><p className="muted">{text}</p><p className="how-step-tip"><Icon name="check" size={13} />{tip}</p></li>)}</ol>
        <div className="how-actions">
          {audience === "customer" ? <a className="btn btn-accent" href="#services">Choose a service <Icon name="arrow-right" size={14} /></a> : <Link className="btn btn-accent" to="/offer-service">List your service <Icon name="arrow-right" size={14} /></Link>}
          <Link className="btn btn-outline" to="/how-it-works">Read the full guide</Link>
        </div>
      </section>
      {user?.role !== "provider" && <section className="provider-invite"><div className="invite-mark"><Icon name="briefcase-business" size={25} /></div><div className="grow"><p className="eyebrow">FOR LOCAL PROFESSIONALS</p><h2>Grow your service business with FixItNow</h2><p className="muted">Create a provider profile, set your service rates and working hours, and manage booking requests in one place.</p></div><Link to="/offer-service" className="btn btn-accent btn-lg">List your service <Icon name="arrow-right" size={17} /></Link></section>}

      <DownloadApp />
      <section className="home-closing-quote container-inner" aria-label="About FixItNow">
        <strong>FixItNow</strong> · trusted help for your home
        <p>Compare local professionals. Book with confidence.</p>
      </section>
    </>
  );
}
