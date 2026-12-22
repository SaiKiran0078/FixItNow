import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, errorMessage, isAbort, safeStorage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useMeta } from "../context/meta.jsx";
import { useToast } from "../context/toast.jsx";
import Avatar from "../components/Avatar.jsx";
import Stars from "../components/Stars.jsx";
import Icon from "../components/Icon.jsx";
import FavouriteButton from "../components/FavouriteButton.jsx";
import { PageSkeleton, Skeleton } from "../components/Skeleton.jsx";
import { EmptyState } from "../components/States.jsx";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { WEEKDAYS, addDays, formatDate, friendlyHour, money, pluralize, timeRange } from "../lib/format.js";

const ADDRESS_KEY = "fixitnow_address";

export default function ProviderPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const meta = useMeta();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const page = useGet(`/providers/${id}`);
  useTitle(page.data?.provider.name);

  const today = meta.today;
  const [date, setDate] = useState(today);
  const [duration, setDuration] = useState(1);
  const [hour, setHour] = useState(null);
  const [slots, setSlots] = useState(null);
  const [slotsError, setSlotsError] = useState("");
  const [reload, setReload] = useState(0);
  const [form, setForm] = useState({ address: safeStorage.get(ADDRESS_KEY) || "", notes: "" });
  const [savedAddresses, setSavedAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [bookError, setBookError] = useState("");
  const [busy, run] = useAction();
  const calendar = useGet(`/providers/${id}/calendar`, { days: 14, duration }, [reload]);

  useEffect(() => { setDate(today); }, [today]);
  useEffect(() => {
    if (user?.role !== "customer") return undefined;
    let active = true;
    api.get("/addresses").then((result) => {
      if (!active) return;
      const rows = result.addresses || [];
      setSavedAddresses(rows);
      const preferred = rows.find((row) => row.isDefault) || rows[0];
      if (preferred) {
        setSelectedAddressId(String(preferred.id));
        setForm((current) => ({ ...current, address: [preferred.address, preferred.city, preferred.postalCode].filter(Boolean).join(", ") }));
      }
    }).catch(() => {});
    return () => { active = false; };
  }, [user?.role]);
  useEffect(() => {
    const ctrl = new AbortController();
    setSlots(null); setSlotsError(""); setHour(null);
    api.get(`/providers/${id}/slots`, { date, duration }, ctrl.signal)
      .then((r) => setSlots(r.slots))
      .catch((e) => { if (!isAbort(e)) { setSlots([]); setSlotsError(errorMessage(e)); } });
    return () => ctrl.abort();
  }, [id, date, duration, reload]);

  const days = useMemo(() => calendar.data?.days || Array.from({ length: 14 }, (_, i) => ({ date: addDays(today, i), free: null })), [calendar.data, today]);

  const book = (e) => {
    e.preventDefault(); setBookError("");
    run(async () => {
      try {
        await api.post("/bookings", { providerId: Number(id), date, startHour: hour, durationHours: duration, address: form.address.trim(), notes: form.notes.trim() || undefined });
        safeStorage.set(ADDRESS_KEY, form.address.trim());
        toast.success("Request sent. You will be notified when the pro replies.");
        navigate("/bookings");
      } catch (err) { setBookError(errorMessage(err)); setReload((k) => k + 1); } // someone may have just taken the slot
    });
  };

  if (page.error && !page.data) {
    return <EmptyState icon="search" title={page.error} action={<Link className="btn" to="/">Back to search</Link>}>This provider may no longer be listed.</EmptyState>;
  }
  if (!page.data) return <PageSkeleton />;
  const { provider: p, availability, reviews, ratingBreakdown } = page.data;
  const base = p.hourlyRateMinor * duration;
  const gst = Math.floor((base * meta.gstPercent * 2 + 100) / 200);

  return (
    <>
      <button type="button" className="link muted small" onClick={() => navigate(location.key !== "default" ? -1 : "/")}>← Back to search</button>
      <div className="split wide-left top-gap">
        <section className="stack">
          <div className="card profile-head">
            <div className="row top">
              <Avatar name={p.name} size="lg" />
              <div className="grow">
                <div className="row between top"><h1>{p.name}</h1><FavouriteButton providerId={p.id} initial={p.favourite} label /></div>
                <p>{p.category.icon} {p.category.name} · {p.headline}</p>
                {p.verified && <p className="verified-profile-label"><Icon name="shield-check" size={15}/> Identity and credentials reviewed by FixItNow</p>}
                <p className="muted row tight"><Icon name="pin" size={15} /> {p.city} · serves within {p.serviceRadiusKm} km</p>
              </div>
            </div>
            <div className="stat-row">
              <div className="stat"><b>{money(p.hourlyRateMinor)}</b><span>per hour</span></div>
              <div className="stat"><b>{p.rating != null ? `${p.rating} ★` : "New"}</b><span>{pluralize(p.reviewCount, "review")}</span></div>
              <div className="stat"><b>{p.jobsCompleted}</b><span>jobs done</span></div>
              {p.experienceYears > 0 && <div className="stat"><b>{p.experienceYears} yrs</b><span>experience</span></div>}
            </div>
          </div>
          {p.bio && <div className="card"><h3>About {p.name.split(" ")[0]}</h3><p>{p.bio}</p></div>}
          <div className="card">
            <h3>Working hours</h3>
            <ul className="plain hours">
              {availability.length === 0 && <li className="muted">Not set yet.</li>}
              {availability.map((a) => <li key={a.weekday} className="row between"><span>{WEEKDAYS[a.weekday]}</span><span className="muted">{timeRange(a.startHour, a.endHour - a.startHour)}</span></li>)}
            </ul>
          </div>
          <div className="card">
            <h3>Reviews</h3>
            {p.reviewCount > 0 && (
              <div className="row wrap rating-sum">
                <div className="center"><div className="big-rating">{p.rating}</div><Stars value={p.rating} /><p className="small muted">{pluralize(p.reviewCount, "review")}</p></div>
                <div className="breakdown grow">
                  {[5, 4, 3, 2, 1].map((n) => (
                    <div key={n} className="bar-row"><span>{n}★</span>
                      <div className="bar" role="img" aria-label={`${ratingBreakdown[n]} of ${p.reviewCount} reviews gave ${n} stars`}><div className="bar-fill" style={{ width: `${(ratingBreakdown[n] / p.reviewCount) * 100}%` }} /></div>
                      <span className="muted">{ratingBreakdown[n]}</span></div>
                  ))}
                </div>
              </div>
            )}
            {reviews.length === 0 && <p className="muted">No reviews yet. Be the first after your job is done.</p>}
            <ul className="plain">
              {reviews.map((r) => (
                <li key={r.id} className="review">
                  <div className="row"><Stars value={r.rating} /> <strong>{r.customerName}</strong></div>
                  {r.comment && <p>{r.comment}</p>}
                  {r.reply && <div className="reply"><b>{p.name.split(" ")[0]} replied</b><p>{r.reply}</p></div>}
                </li>
              ))}
            </ul>
          </div>
        </section>

        <aside className="card stack booking-panel" aria-label="Book a slot">
          <h2>Book a slot</h2>
          <div className="quote-profile-cta"><b>Need a custom estimate?</b><p className="muted tiny">Describe a larger repair and compare written quotes before booking.</p><Link className="btn btn-outline btn-sm" to="/quotes">Request a quote <Icon name="arrow-up-right" size={14}/></Link></div>
          {!user && <div className="alert info"><Link to="/login" state={{ from: location }}>Log in</Link> or <Link to="/register">sign up</Link> as a customer to book.</div>}
          {user?.role === "provider" && <div className="alert info">Providers cannot book services. Use a customer account.</div>}

          <div className="date-strip" role="group" aria-label="Choose a date">
            {days.map((d) => {
              const closed = d.free === 0;
              return (
                <button key={d.date} type="button" className={`date-btn ${d.date === date ? "active" : ""} ${closed ? "closed" : ""}`} aria-pressed={d.date === date}
                  aria-label={`${formatDate(d.date, { weekday: "long", day: "numeric", month: "long" })}${d.free != null ? `, ${d.dayOff ? "day off" : pluralize(d.free, "free slot")}` : ""}`} onClick={() => setDate(d.date)}>
                  <small>{d.date === today ? "Today" : formatDate(d.date, { weekday: "short" })}</small>
                  <b>{formatDate(d.date, { day: "numeric" })}</b>
                  <small>{d.free == null ? "·" : d.dayOff ? "off" : d.free === 0 ? "full" : `${d.free} free`}</small>
                </button>
              );
            })}
          </div>
          <label>Or pick any date <span className="field-hint">(up to {meta.maxAdvanceDays} days ahead)</span>
            <input type="date" min={today} max={addDays(today, meta.maxAdvanceDays)} value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
          </label>
          <label>How long do you need?
            <select value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
              {[1, 2, 3, 4, 6, 8].filter((n) => n <= meta.maxDurationHours).map((n) => <option key={n} value={n}>{pluralize(n, "hour")}</option>)}
            </select>
          </label>

          <div>
            <p className="small muted slot-date">{formatDate(date)}</p>
            {slots === null ? <div className="slots">{[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} height={40} />)}</div>
              : slotsError ? <p className="alert error" role="alert">{slotsError}</p>
              : slots.length === 0 ? <p className="muted">No free {duration > 1 ? `${duration}-hour ` : ""}slots on this day. Try another date{duration > 1 ? " or a shorter job" : ""}.</p>
              : (
                <div className="slots" role="radiogroup" aria-label="Start times">
                  {slots.map((s) => (
                    <button key={s.startHour} type="button" role="radio" aria-checked={hour === s.startHour} className={`slot ${hour === s.startHour ? "active" : ""}`} onClick={() => setHour(s.startHour)}>{friendlyHour(s.startHour)}</button>
                  ))}
                </div>
              )}
          </div>

          {user?.role === "customer" && hour != null && (
            <form className="stack" onSubmit={book}>
              {savedAddresses.length > 0 && <label>Use a saved address<select value={selectedAddressId} onChange={(event) => {
                const selected = savedAddresses.find((row) => String(row.id) === event.target.value);
                setSelectedAddressId(event.target.value);
                setForm((current) => ({ ...current, address: selected ? [selected.address, selected.city, selected.postalCode].filter(Boolean).join(", ") : "" }));
              }}><option value="">Enter a different address</option>{savedAddresses.map((row) => <option key={row.id} value={row.id}>{row.label} · {[row.city, row.postalCode].filter(Boolean).join(" ")}</option>)}</select></label>}
              <label>Service address<input required minLength={5} maxLength={255} autoComplete="street-address" placeholder="Flat 4B, MG Road, Hyderabad" value={form.address} onChange={(e) => { setSelectedAddressId(""); setForm({ ...form, address: e.target.value }); }} /></label>
              <label>What needs fixing? <span className="field-hint">(optional)</span><textarea maxLength={1000} placeholder="Kitchen tap is leaking under the sink" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></label>
              <div className="summary">
                <b>{formatDate(date, { weekday: "long", day: "numeric", month: "long" })}</b> · {timeRange(hour, duration)}
                <dl>
                  <div><dt>{money(p.hourlyRateMinor)} × {pluralize(duration, "hr")}</dt><dd>{money(base)}</dd></div>
                  <div><dt>GST {meta.gstPercent}%</dt><dd>{money(gst)}</dd></div>
                  <div className="total"><dt>Estimated total</dt><dd>{money(base + gst)}</dd></div>
                </dl>
                <span className="muted small">Billed for hours actually worked. You pay the pro directly after the job.</span>
              </div>
              <button className="btn btn-lg btn-block" disabled={busy}>{busy ? "Sending request…" : `Request ${friendlyHour(hour)} on ${formatDate(date, { day: "numeric", month: "short" })}`}</button>
            </form>
          )}
          {user?.role === "customer" && hour == null && slots?.length > 0 && <p className="muted small">Pick a start time to continue.</p>}
          {bookError && <p className="alert error" role="alert">{bookError}</p>}
        </aside>
      </div>
    </>
  );
}
