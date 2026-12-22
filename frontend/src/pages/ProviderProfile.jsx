import { useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useMeta } from "../context/meta.jsx";
import { useToast } from "../context/toast.jsx";
import { PageSkeleton } from "../components/Skeleton.jsx";
import { ErrorState } from "../components/States.jsx";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { CITIES, WEEKDAYS, formatDate, friendlyHour, toMinor } from "../lib/format.js";
import Icon from "../components/Icon.jsx";

const ORDER = [1, 2, 3, 4, 5, 6, 0]; // Monday first
const blank = { categorySlug: "", headline: "", bio: "", hourlyRate: "", city: CITIES[0].name, lat: CITIES[0].lat, lng: CITIES[0].lng, serviceRadiusKm: 10, experienceYears: 0, isActive: true,
  hours: Object.fromEntries(ORDER.map((d) => [d, { on: d >= 1 && d <= 5, start: 9, end: 17 }])) };

function toForm(p) {
  const hours = Object.fromEntries(ORDER.map((d) => [d, { on: false, start: 9, end: 17 }]));
  for (const a of p.availability) hours[a.weekday] = { on: true, start: a.startHour, end: a.endHour };
  return { categorySlug: p.category.slug, headline: p.headline, bio: p.bio || "", hourlyRate: String(p.hourlyRateMinor / 100), city: p.city, lat: p.lat, lng: p.lng, serviceRadiusKm: p.serviceRadiusKm, experienceYears: p.experienceYears, isActive: p.isActive, hours };
}

function TimeOff() {
  const meta = useMeta();
  const toast = useToast();
  const list = useGet("/providers/me/time-off");
  const [date, setDate] = useState("");
  const [reason, setReason] = useState("");
  const [busy, run] = useAction();
  const add = (e) => { e.preventDefault(); run(async () => {
    try { await api.post("/providers/me/time-off", { date, reason: reason.trim() || undefined }); setDate(""); setReason(""); toast.success("Day off added."); list.reload(); } catch (err) { toast.error(errorMessage(err)); }
  }); };
  const remove = (id) => run(async () => { try { await api.del(`/providers/me/time-off/${id}`); list.reload(); } catch (err) { toast.error(errorMessage(err)); } });
  const items = list.data?.timeOff || [];
  return (
    <section className="card stack" aria-labelledby="off-h">
      <div><h2 id="off-h">Days off</h2><p className="muted small">Customers cannot book you on these days. Days with bookings must be cancelled first.</p></div>
      <form className="row wrap end-align" onSubmit={add}>
        <label className="grow">Date<input type="date" required min={meta.today} value={date} onChange={(e) => setDate(e.target.value)} /></label>
        <label className="grow">Reason <span className="field-hint">(optional)</span><input maxLength={120} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <button className="btn" disabled={busy || !date}>Add day off</button>
      </form>
      {items.length === 0 ? <p className="muted small">No days off planned.</p> : (
        <ul className="plain">{items.map((t) => <li key={t.id} className="row between line"><span><b>{formatDate(t.date)}</b>{t.reason && <span className="muted"> · {t.reason}</span>}</span><button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => remove(t.id)} aria-label={`Remove day off on ${formatDate(t.date)}`}>Remove</button></li>)}</ul>
      )}
    </section>
  );
}


function VerificationPanel() {
  const toast = useToast();
  const state = useGet("/providers/me/verification");
  const [busy, run] = useAction();
  const [form, setForm] = useState({ identityDocumentType: "driving_licence", identityName: "", certificateTitle: "", certificateIssuer: "", experienceYears: 0, portfolioUrl: "" });
  const current = state.data?.verification;
  const locked = current?.status === "pending" || current?.status === "verified";
  const set = (key) => (event) => setForm((f) => ({ ...f, [key]: event.target.value }));
  function submit(event) {
    event.preventDefault();
    run(async () => {
      try {
        const result = await api.post("/providers/me/verification", { ...form, experienceYears: Number(form.experienceYears), certificateTitle: form.certificateTitle.trim() || undefined, certificateIssuer: form.certificateIssuer.trim() || undefined, portfolioUrl: form.portfolioUrl.trim() || undefined });
        toast.success("Verification request submitted. A reviewer will check the details before a badge is shown.");
        state.setData({ verification: result.verification });
      } catch (error) { toast.error(errorMessage(error)); }
    });
  }
  return <section className="card verification-panel stack" aria-labelledby="verification-heading">
    <div className="row between top"><div><p className="eyebrow">TRUST & CREDENTIALS</p><h2 id="verification-heading">Professional verification</h2><p className="muted small">Request a genuine profile check. A verified badge appears publicly only after reviewer approval.</p></div><span className={`verification-state state-${current?.status || "not_submitted"}`}>{current?.status === "verified" ? <><Icon name="shield-check" size={14}/> Verified</> : current?.status === "pending" ? "In review" : current?.status === "rejected" ? "Needs update" : "Not submitted"}</span></div>
    {state.loading && !state.data && <p className="muted small">Loading verification status…</p>}
    {current?.status === "verified" && <p className="alert success"><Icon name="badge-check" size={16}/> Your identity and submitted professional credentials have been reviewed. Your public profile now displays the verified badge.</p>}
    {current?.status === "pending" && <p className="alert info">Your request was submitted on {current.submittedAt ? new Date(current.submittedAt).toLocaleDateString() : "recently"}. It will remain pending until a reviewer completes the check.</p>}
    {current?.status === "rejected" && <p className="alert error">{current.reviewNote || "The reviewer requested updated information."} You can submit updated details below.</p>}
    {!locked && <form className="stack" onSubmit={submit}>
      <div className="grid-2"><label>Identity document type<select value={form.identityDocumentType} onChange={set("identityDocumentType")}><option value="driving_licence">Driving licence</option><option value="aadhaar">Aadhaar (show in person only)</option><option value="passport">Passport</option><option value="voter_id">Voter ID</option><option value="business_registration">Business registration</option></select></label><label>Name on the document<input required minLength={2} maxLength={100} value={form.identityName} onChange={set("identityName")} placeholder="Your legal name"/></label></div>
      <div className="grid-2"><label>Trade certificate / qualification <span className="field-hint">(optional)</span><input maxLength={120} value={form.certificateTitle} onChange={set("certificateTitle")} placeholder="e.g. Electrical safety certificate"/></label><label>Issuing organisation <span className="field-hint">(optional)</span><input maxLength={120} value={form.certificateIssuer} onChange={set("certificateIssuer")} placeholder="Training board or institute"/></label></div>
      <div className="grid-2"><label>Years of experience<input type="number" min={0} max={60} value={form.experienceYears} onChange={set("experienceYears")}/></label><label>Portfolio URL <span className="field-hint">(optional, HTTPS)</span><input type="url" placeholder="https://…" value={form.portfolioUrl} onChange={set("portfolioUrl")}/></label></div>
      <p className="tiny muted"><Icon name="lock" size={13}/> For privacy, FixItNow does not collect full government-ID numbers or store ID scans here. A reviewer may arrange a secure in-person or live check. Never send OTPs or passwords.</p>
      <button className="btn btn-accent self-start" disabled={busy}>{busy ? "Submitting…" : "Submit for review"}</button>
    </form>}
    {current?.status === "verified" && <p className="muted tiny">Reviewed {current.reviewedAt ? new Date(current.reviewedAt).toLocaleDateString() : "by FixItNow"}.</p>}
  </section>;
}

export default function ProviderProfile() {
  useTitle("My service");
  const toast = useToast();
  const cats = useGet("/categories");
  const mine = useGet("/providers/me");
  const [form, setForm] = useState(blank);
  const [error, setError] = useState("");
  const [busy, run] = useAction();
  const exists = Boolean(mine.data?.profile);

  useEffect(() => { if (mine.data?.profile) setForm(toForm(mine.data.profile)); }, [mine.data]);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const setDay = (d, patch) => setForm({ ...form, hours: { ...form.hours, [d]: { ...form.hours[d], ...patch } } });

  function pickCity(name) {
    const c = CITIES.find((x) => x.name === name);
    setForm({ ...form, city: name, ...(c ? { lat: c.lat, lng: c.lng } : {}) });
  }
  function useMyLocation() {
    navigator.geolocation?.getCurrentPosition((pos) => setForm((f) => ({ ...f, lat: +pos.coords.latitude.toFixed(5), lng: +pos.coords.longitude.toFixed(5) })), () => toast.error("Could not get your location."), { timeout: 10000 });
  }

  const save = (e) => {
    e.preventDefault(); setError("");
    const minor = toMinor(form.hourlyRate);
    if (minor === null) return setError("Hourly rate must be a number such as 450 or 499.50");
    const availability = ORDER.filter((d) => form.hours[d].on).map((d) => ({ weekday: d, startHour: Number(form.hours[d].start), endHour: Number(form.hours[d].end) }));
    run(async () => {
      try {
        const body = { ...form, hourlyRate: minor / 100, lat: Number(form.lat), lng: Number(form.lng), serviceRadiusKm: Number(form.serviceRadiusKm), experienceYears: Number(form.experienceYears), availability };
        delete body.hours;
        await api.put("/providers/me", body);
        toast.success(exists ? "Profile updated." : "Your service is live. Customers can now find you!");
        mine.reload();
      } catch (err) { setError(errorMessage(err)); }
    });
  };

  if (mine.loading && !mine.data) return <PageSkeleton />;
  if (mine.error && !mine.data) return <ErrorState message={mine.error} onRetry={mine.reload} />;

  return (
    <div className="stack">
      <div className="page-head"><div><h1>{exists ? "My service" : "Set up your service"}</h1><p className="muted">{exists ? "Keep your details and hours up to date so customers can book you." : "A few details and customers can start booking you."}</p></div></div>
      <form className="card stack" onSubmit={save} noValidate>
        <div className="grid-2">
          <label>Service category
            <select required value={form.categorySlug} onChange={set("categorySlug")}><option value="">Choose…</option>{(cats.data?.categories || []).map((c) => <option key={c.slug} value={c.slug}>{c.icon} {c.name}</option>)}</select>
          </label>
          <label>Hourly rate (₹)<input inputMode="decimal" required placeholder="450" value={form.hourlyRate} onChange={set("hourlyRate")} /></label>
        </div>
        <label>Headline<input required maxLength={120} placeholder="Leaks, taps and geysers fixed same day" value={form.headline} onChange={set("headline")} /></label>
        <label>About you <span className="field-hint">(optional)</span><textarea rows={3} maxLength={1000} value={form.bio} onChange={set("bio")} /></label>
        <div className="grid-3">
          <label>City<select value={CITIES.some((c) => c.name === form.city) ? form.city : "__custom"} onChange={(e) => e.target.value !== "__custom" && pickCity(e.target.value)}>{CITIES.map((c) => <option key={c.name}>{c.name}</option>)}<option value="__custom">Other (type below)</option></select></label>
          <label>Serves within (km)<input type="number" min={1} max={100} value={form.serviceRadiusKm} onChange={set("serviceRadiusKm")} /></label>
          <label>Years of experience<input type="number" min={0} max={60} value={form.experienceYears} onChange={set("experienceYears")} /></label>
        </div>
        <div className="grid-3">
          <label>City name<input required value={form.city} onChange={set("city")} /></label>
          <label>Latitude<input type="number" step="any" required value={form.lat} onChange={set("lat")} /></label>
          <label>Longitude<input type="number" step="any" required value={form.lng} onChange={set("lng")} /></label>
        </div>
        <button type="button" className="btn btn-ghost btn-sm self-start" onClick={useMyLocation}>Use my current location for the map pin</button>

        <fieldset className="hours-editor">
          <legend>Working hours</legend>
          {ORDER.map((d) => {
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
        <label className="check"><input type="checkbox" checked={form.isActive} onChange={(e) => setForm({ ...form, isActive: e.target.checked })} /> Show me in search results and accept new bookings</label>
        {error && <p className="alert error" role="alert">{error}</p>}
        <button className="btn btn-lg" disabled={busy}>{busy ? "Saving…" : exists ? "Save changes" : "Publish my service"}</button>
      </form>
      {exists && <><TimeOff /><VerificationPanel /></>}
    </div>
  );
}
