import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errorMessage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { formatDate, timeRange } from "../lib/format.js";
import { useToast } from "../context/toast.jsx";
import Icon from "../components/Icon.jsx";
import { ErrorState } from "../components/States.jsx";

const STAGES = [
  ["confirmed", "Confirmed", "The professional accepted your booking."],
  ["on_the_way", "On the way", "The professional is travelling to you."],
  ["arrived", "Arrived", "The professional has reached the service address."],
  ["completed", "Completed", "The work is marked complete."],
];

export default function Tracking() {
  const { id } = useParams();
  const { user } = useAuth();
  const isProvider = user?.role === "provider";
  useTitle("Job tracking");
  const booking = useGet(`/bookings/${id}`);
  const tracking = useGet(`/bookings/${id}/tracking`);
  const [busy, run] = useAction();
  const [sharingBusy, setSharingBusy] = useState(false);
  const [note, setNote] = useState("");
  const [locationError, setLocationError] = useState("");
  const watchId = useRef(null);
  const lastSent = useRef(0);
  const toast = useToast();
  const b = booking.data?.booking;
  const t = tracking.data?.tracking;
  const currentIndex = Math.max(0, STAGES.findIndex(([key]) => key === t?.stage));

  useEffect(() => {
    if (isProvider || !t || !["confirmed", "on_the_way", "arrived"].includes(t.stage)) return undefined;
    const timer = window.setInterval(() => tracking.reload(), 12000);
    return () => window.clearInterval(timer);
  }, [isProvider, t?.stage, tracking.reload]);

  useEffect(() => {
    if (!isProvider || !t?.shareLocation || !navigator.geolocation) return undefined;
    const sendPosition = (position) => {
      const now = Date.now();
      if (now - lastSent.current < 12000) return;
      lastSent.current = now;
      api.patch(`/bookings/${id}/tracking`, { lat: position.coords.latitude, lng: position.coords.longitude }).catch((e) => setLocationError(errorMessage(e)));
    };
    const stopOnError = (error) => {
      setLocationError(error.message || "Location permission was lost. Sharing has been paused.");
      api.patch(`/bookings/${id}/tracking`, { shareLocation: false }).catch(() => {});
    };
    watchId.current = navigator.geolocation.watchPosition(sendPosition, stopOnError, { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 });
    const refreshTimer = window.setInterval(() => navigator.geolocation.getCurrentPosition(sendPosition, stopOnError, { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 }), 20000);
    return () => { if (watchId.current !== null) navigator.geolocation.clearWatch(watchId.current); window.clearInterval(refreshTimer); watchId.current = null; };
  }, [id, isProvider, t?.shareLocation]);

  async function update(payload, success) {
    await run(async () => {
      try { const data = await api.patch(`/bookings/${id}/tracking`, payload); tracking.setData(data); setLocationError(""); toast.success(success); }
      catch (e) { toast.error(errorMessage(e)); }
    });
  }
  function startSharing() {
    if (!navigator.geolocation) return setLocationError("This browser does not support location sharing.");
    setSharingBusy(true); setLocationError("");
    navigator.geolocation.getCurrentPosition(async (position) => {
      await update({ shareLocation: true, lat: position.coords.latitude, lng: position.coords.longitude }, "Location sharing is on while this tracking page is open.");
      setSharingBusy(false);
    }, (error) => { setLocationError(error.message || "Allow location access to share your position."); setSharingBusy(false); }, { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 });
  }
  function stopSharing() { update({ shareLocation: false }, "Location sharing stopped."); }
  function changeStage(stage) { update({ stage, note: note.trim() || undefined }, stage === "on_the_way" ? "Customer notified that you are on the way." : "Customer notified that you have arrived."); setNote(""); }

  if (booking.loading && !b) return <div className="card pad">Loading booking…</div>;
  if (booking.error && !b) return <ErrorState message={booking.error}/>;
  if (tracking.error && !tracking.data) return <ErrorState message={tracking.error} onRetry={tracking.reload}/>;
  if (!b || !t) return null;

  const mapUrl = t.shareLocation && Number.isFinite(t.lat) && Number.isFinite(t.lng) ? `https://www.openstreetmap.org/?mlat=${t.lat}&mlon=${t.lng}#map=17/${t.lat}/${t.lng}` : "";
  return <div className="tracking-page stack">
    <div className="page-head"><div><p className="eyebrow">BOOKING #{b.id}</p><h1>Job progress</h1><p className="muted">{b.category} · {formatDate(b.date)} · {timeRange(b.startHour, b.durationHours)}</p></div><Link className="btn btn-outline btn-sm" to="/bookings"><Icon name="arrow-left" size={15}/> Back to bookings</Link></div>
    <section className="card tracking-card stack">
      <div className="row between wrap"><div><p className="eyebrow">LIVE JOB STATUS</p><h2>{STAGES.find(([key]) => key === t.stage)?.[1] || "Awaiting confirmation"}</h2><p className="muted small">{STAGES.find(([key]) => key === t.stage)?.[2] || "The professional will update progress after accepting the booking."}</p></div><span className={`status-pill status-${t.stage}`}>{t.stage?.replaceAll("_", " ")}</span></div>
      <div className="tracking-steps">{STAGES.map(([key, title], index) => <div className={`tracking-step ${index <= currentIndex && t.stage !== "awaiting_confirmation" ? "done" : ""} ${key === t.stage ? "current" : ""}`} key={key}><span className="tracking-step-mark">{index < currentIndex ? <Icon name="check" size={15}/> : index + 1}</span><b>{title}</b></div>)}</div>
      {isProvider && b.status === "confirmed" && t.stage !== "completed" && <div className="tracking-provider-controls"><h3>Update the customer</h3><label>Optional update<textarea rows={2} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Traffic is heavier than expected; arriving in 15 minutes."/></label><div className="row wrap">{t.stage === "confirmed" && <button className="btn btn-accent" disabled={busy} onClick={() => changeStage("on_the_way")}><Icon name="navigation" size={16}/> Mark on the way</button>}{t.stage === "on_the_way" && <button className="btn btn-accent" disabled={busy} onClick={() => changeStage("arrived")}><Icon name="map-pin-check" size={16}/> Mark arrived</button>}</div>
        <div className="tracking-share-control"><div><b><Icon name="radio-tower" size={16}/> Share live location</b><p className="muted tiny">Optional. Your latest position is visible only to this booking’s customer. Sharing stops when you switch it off or mark the job complete.</p></div>{t.shareLocation ? <button className="btn btn-outline btn-sm" disabled={busy} onClick={stopSharing}>Stop sharing</button> : <button className="btn btn-outline btn-sm" disabled={sharingBusy || busy || !["confirmed", "on_the_way", "arrived"].includes(t.stage)} onClick={startSharing}>{sharingBusy ? "Getting GPS…" : "Share my location"}</button>}</div>
      </div>}
      {!isProvider && t.shareLocation && mapUrl && <div className="tracking-location-card"><span className="tracking-location-icon"><Icon name="map-pin" size={20}/></span><div className="grow"><b>Professional is sharing their location</b><p className="muted tiny">Last position update: {t.locationUpdatedAt ? new Date(t.locationUpdatedAt).toLocaleTimeString() : "just now"}. The position refreshes while the professional’s tracking page is active.</p></div><a className="btn btn-outline btn-sm" href={mapUrl} target="_blank" rel="noreferrer">Open map <Icon name="external-link" size={14}/></a></div>}
      {!isProvider && !t.shareLocation && b.status === "confirmed" && <p className="muted small"><Icon name="shield-check" size={15}/> The professional has not enabled location sharing. You can still follow the booking milestones below.</p>}
      {locationError && <p className="alert error" role="alert">{locationError}</p>}
    </section>
    <section className="card tracking-card"><h3>Progress history</h3>{t.events?.length ? <ol className="tracking-timeline">{t.events.map((event, index) => <li key={`${event.stage}-${index}`}><span className="timeline-dot"/><div><b>{STAGES.find(([key]) => key === event.stage)?.[1] || event.stage}</b>{event.note && <p className="small muted">{event.note}</p>}<span className="tiny muted">{event.actorName ? `${event.actorName} · ` : ""}{event.createdAt ? new Date(event.createdAt).toLocaleString() : ""}</span></div></li>)}</ol> : <p className="muted small">Progress history will appear after the professional confirms.</p>}</section>
    <p className="tiny muted">Location sharing is optional and booking-scoped. FixItNow stores only the latest shared point, not a route history. Keep this page open while sharing.</p>
  </div>;
}
