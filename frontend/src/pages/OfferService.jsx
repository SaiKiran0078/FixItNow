import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import Icon from "../components/Icon.jsx";
import PasswordInput from "../components/PasswordInput.jsx";
import { PageSkeleton } from "../components/Skeleton.jsx";
import { ErrorState } from "../components/States.jsx";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { api, errorMessage, safeStorage } from "../lib/api.js";
import { CITIES, WEEKDAYS, friendlyHour, money, toMinor } from "../lib/format.js";
import { DAY_ORDER, DRAFT_KEY, OTHER_CITY, accountError, blankListing, cityOf, restoreDraft, stepError, toProfileBody } from "../lib/listing.js";

const STEPS = ["Your service", "Price and area", "Working hours", "Publish"];

function Intro() {
  return (
    <header className="offer-hero">
      <p className="eyebrow">FOR LOCAL PROFESSIONALS</p>
      <h1>List your service.<br /><span>Get booked nearby.</span></h1>
      <p>Four short steps. Your draft is saved on this device as you type.</p>
    </header>
  );
}

function Notice({ title, children }) {
  return <><Intro /><section className="card stack offer-notice"><h2>{title}</h2>{children}</section></>;
}

export default function OfferService() {
  useTitle("List your service");
  const { user, loading, register, logout } = useAuth();
  const isProvider = user?.role === "provider";
  const cats = useGet("/categories");
  const mine = useGet(isProvider ? "/providers/me" : null);
  const [form, setForm] = useState(() => restoreDraft(safeStorage.get(DRAFT_KEY)));
  const [account, setAccount] = useState({ name: "", email: "", phone: "", password: "" });
  const [step, setStep] = useState(0);
  const [error, setError] = useState("");
  const [locating, setLocating] = useState(false);
  const [published, setPublished] = useState(null);
  const [busy, run] = useAction();
  const heading = useRef(null);
  const moved = useRef(false);

  useEffect(() => { if (!published) safeStorage.set(DRAFT_KEY, JSON.stringify(form)); }, [form, published]);
  // After moving between steps, take keyboard and screen-reader users to the new step.
  useEffect(() => { if (moved.current) heading.current?.focus(); }, [step]);

  const set = (key) => (e) => { setError(""); setForm((f) => ({ ...f, [key]: e.target.value })); };
  const setDay = (day, patch) => { setError(""); setForm((f) => ({ ...f, hours: { ...f.hours, [day]: { ...f.hours[day], ...patch } } })); };
  const setAcc = (key) => (e) => { setError(""); setAccount((a) => ({ ...a, [key]: e.target.value })); };
  const goTo = (next) => { moved.current = true; setError(""); setStep(next); };

  function locate() {
    if (!navigator.geolocation) return setError("This browser cannot share your location. Choose a city from the list.");
    setLocating(true); setError("");
    navigator.geolocation.getCurrentPosition(
      (pos) => { setLocating(false); setForm((f) => ({ ...f, pin: { lat: +pos.coords.latitude.toFixed(5), lng: +pos.coords.longitude.toFixed(5) } })); },
      () => { setLocating(false); setError("Could not get your location. Allow location access or choose a city from the list."); },
      { enableHighAccuracy: true, timeout: 12000 },
    );
  }

  function submit(event) {
    event.preventDefault();
    const problem = step < 3 ? stepError(step, form) : [0, 1, 2].map((s) => stepError(s, form)).find(Boolean) || (user ? "" : accountError(account));
    if (problem) return setError(problem);
    if (step < 3) return goTo(step + 1);
    setError("");
    run(async () => {
      try {
        // If publishing fails after sign-up, the person stays signed in and can simply press Publish again.
        if (!user) await register({ name: account.name.trim(), email: account.email.trim(), phone: account.phone.trim(), password: account.password, role: "provider" });
        const result = await api.put("/providers/me", toProfileBody(form));
        safeStorage.remove(DRAFT_KEY);
        setPublished(result.profile);
        window.scrollTo(0, 0);
      } catch (err) { setError(errorMessage(err)); }
    });
  }

  if (published) {
    return (
      <Notice title="Your service is live 🎉">
        <p>Customers near {published.city} can now find and book you.</p>
        <div className="row wrap">
          <Link className="btn btn-accent" to={`/providers/${published.id}`}>View my public profile</Link>
          <Link className="btn btn-outline" to="/profile">Add days off or get verified</Link>
          <Link className="btn btn-ghost" to="/bookings">Go to my jobs</Link>
        </div>
      </Notice>
    );
  }
  if (loading || (isProvider && mine.loading && !mine.data)) return <PageSkeleton />;
  if (isProvider && mine.error && !mine.data) return <ErrorState message={mine.error} onRetry={mine.reload} />;
  if (isProvider && mine.data?.profile) {
    return (
      <Notice title="You are already listed">
        <p>Update your price, area or hours from My service.</p>
        <div className="row wrap"><Link className="btn btn-accent" to="/profile">Manage my service</Link><Link className="btn btn-outline" to={`/providers/${mine.data.profile.id}`}>View public profile</Link></div>
      </Notice>
    );
  }
  if (user?.role === "customer") {
    return (
      <Notice title="You are signed in as a customer">
        <p>Offering services needs a separate professional account with a different email address. Your customer bookings stay where they are.</p>
        <div className="row wrap"><button type="button" className="btn btn-accent" onClick={logout}>Log out and list my service</button><Link className="btn btn-outline" to="/">Keep browsing</Link></div>
      </Notice>
    );
  }

  const categories = cats.data?.categories || [];
  const category = categories.find((c) => c.slug === form.categorySlug);
  const rate = toMinor(form.hourlyRate);
  const openDays = DAY_ORDER.filter((d) => form.hours[d].on);

  return (
    <>
      <Intro />
      <ol className="wizard-steps" aria-label="Progress">
        {STEPS.map((label, index) => (
          <li key={label} className={index === step ? "current" : index < step ? "done" : ""}>
            <button type="button" disabled={index >= step} aria-current={index === step ? "step" : undefined} onClick={() => goTo(index)}>
              <span>{index < step ? <Icon name="check" size={14} /> : index + 1}</span>{label}
            </button>
          </li>
        ))}
      </ol>
      <div className="offer-layout">
        <form className="card stack wizard-card" onSubmit={submit} noValidate>
          <h2 ref={heading} tabIndex={-1}>{STEPS[step]}</h2>

          {step === 0 && <>
            <p className="muted">What do you do? Pick one and describe it in a sentence.</p>
            {cats.error && <ErrorState message={cats.error} onRetry={cats.reload} />}
            <fieldset className="category-picker"><legend>Service</legend>
              {categories.map((c) => (
                <label key={c.slug} className={form.categorySlug === c.slug ? "selected" : ""}>
                  <input type="radio" name="category" value={c.slug} checked={form.categorySlug === c.slug} onChange={set("categorySlug")} />
                  <span aria-hidden="true">{c.icon}</span>{c.name}
                </label>
              ))}
            </fieldset>
            <label>Headline<input maxLength={120} placeholder="Leaks, taps and geysers fixed same day" value={form.headline} onChange={set("headline")} /></label>
            <label>About you <span className="field-hint">(optional)</span><textarea rows={4} maxLength={1000} placeholder="Your experience, the jobs you take and the tools you bring." value={form.bio} onChange={set("bio")} /></label>
            <label>Years of experience<input type="number" inputMode="numeric" min={0} max={60} value={form.experienceYears} onChange={set("experienceYears")} /></label>
          </>}

          {step === 1 && <>
            <p className="muted">Set a clear hourly rate and where you can travel.</p>
            <label>Hourly rate (₹)<input inputMode="decimal" placeholder="450" value={form.hourlyRate} onChange={set("hourlyRate")} /></label>
            <label>City<select value={form.cityChoice} onChange={(e) => { setError(""); setForm((f) => ({ ...f, cityChoice: e.target.value, pin: null })); }}>
              {CITIES.map((c) => <option key={c.name}>{c.name}</option>)}<option value={OTHER_CITY}>Another city</option>
            </select></label>
            {form.cityChoice === OTHER_CITY && <label>City name<input maxLength={80} value={form.cityName} onChange={set("cityName")} /></label>}
            <div className="row wrap">
              <button type="button" className="btn btn-outline btn-sm" onClick={locate} disabled={locating}><Icon name="locate-fixed" size={15} /> {locating ? "Finding you…" : "Use my current location"}</button>
              <span className="small muted" role="status">{form.pin ? "Exact map pin captured." : form.cityChoice === OTHER_CITY ? "Needed to place you on the map." : "Otherwise your pin is the city centre."}</span>
            </div>
            <label>How far will you travel? (km)<input type="number" inputMode="numeric" min={1} max={100} value={form.serviceRadiusKm} onChange={set("serviceRadiusKm")} /></label>
          </>}

          {step === 2 && <>
            <p className="muted">Customers can only book inside these hours.</p>
            <fieldset className="hours-editor"><legend className="sr-only">Working hours</legend>
              {DAY_ORDER.map((d) => {
                const h = form.hours[d];
                return (
                  <div key={d} className={`hours-row ${h.on ? "" : "off"}`}>
                    <label className="check"><input type="checkbox" checked={h.on} onChange={(e) => setDay(d, { on: e.target.checked })} /> {WEEKDAYS[d]}</label>
                    {h.on ? (
                      <span className="row tight">
                        <select aria-label={`${WEEKDAYS[d]} start`} value={h.start} onChange={(e) => setDay(d, { start: Number(e.target.value) })}>{Array.from({ length: 24 }, (_, i) => <option key={i} value={i}>{friendlyHour(i)}</option>)}</select>
                        <span>to</span>
                        <select aria-label={`${WEEKDAYS[d]} end`} value={h.end} onChange={(e) => setDay(d, { end: Number(e.target.value) })}>{Array.from({ length: 24 }, (_, i) => i + 1).map((i) => <option key={i} value={i}>{friendlyHour(i)}</option>)}</select>
                      </span>
                    ) : <span className="muted small">Day off</span>}
                  </div>
                );
              })}
            </fieldset>
          </>}

          {step === 3 && (user ? <p>Check the preview, then publish. You can change everything later.</p> : <>
            <p className="muted">Create your professional account to publish. Already have one? <Link to="/login" state={{ from: { pathname: "/offer-service" } }}>Log in</Link> and your draft will be waiting.</p>
            <label>Full name<input autoComplete="name" maxLength={100} value={account.name} onChange={setAcc("name")} /></label>
            <label>Email<input type="email" autoComplete="email" value={account.email} onChange={setAcc("email")} /></label>
            <label>Mobile number<input type="tel" autoComplete="tel" placeholder="+91 98765 43210" value={account.phone} onChange={setAcc("phone")} /><span className="field-hint">Shared with a customer only after you confirm their booking.</span></label>
            <PasswordInput label="Password" autoComplete="new-password" minLength={8} value={account.password} onChange={setAcc("password")} hint="At least 8 characters." />
          </>)}

          {error && <p className="alert error" role="alert">{error}</p>}
          <div className="wizard-actions">
            {step > 0 && <button type="button" className="btn btn-outline" onClick={() => goTo(step - 1)} disabled={busy}>Back</button>}
            {step === 0 && <button type="button" className="btn btn-ghost" onClick={() => { setForm(blankListing()); setError(""); }}>Clear form</button>}
            <button className="btn btn-accent btn-lg" disabled={busy}>{step < 3 ? "Continue" : busy ? "Publishing…" : "Publish my service"} <Icon name="arrow-right" size={15} /></button>
          </div>
        </form>

        <aside className="card listing-preview" aria-label="Live preview of your listing">
          <p className="eyebrow">LIVE PREVIEW</p>
          <span className="preview-icon" aria-hidden="true">{category?.icon || "🛠️"}</span>
          <h3>{account.name.trim() || user?.name || "Your name"}</h3>
          <p className="muted small">{category?.name || "Your service"}</p>
          <p className="preview-headline">{form.headline.trim() || "Your headline appears here."}</p>
          <p className="preview-price">{rate ? money(rate) : "₹ —"}<span>/hr</span></p>
          <ul className="plain">
            <li><Icon name="pin" size={14} /> {cityOf(form) || "Your city"} · {form.serviceRadiusKm || "—"} km</li>
            <li><Icon name="calendar-days" size={14} /> {openDays.length ? openDays.map((d) => WEEKDAYS[d].slice(0, 3)).join(", ") : "No working days"}</li>
          </ul>
        </aside>
      </div>
    </>
  );
}
