import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import { api, errorMessage } from "../lib/api.js";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { money, timeAgo } from "../lib/format.js";
import { useToast } from "../context/toast.jsx";
import Icon from "../components/Icon.jsx";
import { EmptyState, ErrorState } from "../components/States.jsx";

const MAX_FILE = 1_200_000;
const ACCEPT = ["image/jpeg", "image/png", "image/webp"];

async function filePayload(file) {
  if (!ACCEPT.includes(file.type)) throw new Error("Use a JPG, PNG or WebP image.");
  if (file.size > MAX_FILE) throw new Error(`${file.name} is larger than 1.2 MB.`);

  // Re-encode through canvas to strip EXIF/GPS metadata before a photo reaches a professional.
  let bitmap;
  try {
    if (typeof createImageBitmap !== "function") throw new Error("Secure photo processing is unavailable in this browser.");
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, 2048 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext("2d", { alpha: file.type !== "image/jpeg" });
    if (!context) throw new Error("Could not prepare this image.");
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, file.type, file.type === "image/jpeg" || file.type === "image/webp" ? 0.86 : undefined));
    if (!blob) throw new Error("Could not prepare this image.");
    if (blob.size > MAX_FILE) throw new Error(`${file.name} is still larger than 1.2 MB after safe image processing.`);
    const reader = new FileReader();
    const dataUrl = await new Promise((resolve, reject) => {
      reader.onerror = () => reject(new Error(`Could not read ${file.name}.`));
      reader.onload = () => resolve(String(reader.result || ""));
      reader.readAsDataURL(blob);
    });
    return { filename: file.name, contentType: blob.type || file.type, dataBase64: dataUrl.split(",")[1] || "" };
  } finally {
    bitmap?.close?.();
  }
}

function QuoteRequestForm({ categories, onCreated, onCancel }) {
  const toast = useToast();
  const [busy, run] = useAction();
  const [photos, setPhotos] = useState([]);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [error, setError] = useState("");
  const location = useMemo(() => {
    try { return JSON.parse(localStorage.getItem("fixitnow_location") || "null"); } catch { return null; }
  }, []);
  const [form, setForm] = useState({ categorySlug: "", title: "", description: "", address: "", city: location?.label || "", lat: location?.lat, lng: location?.lng });
  const [savedAddresses, setSavedAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  useEffect(() => {
    let active = true;
    api.get("/addresses").then((result) => {
      if (!active) return;
      const rows = result.addresses || [];
      setSavedAddresses(rows);
      const preferred = rows.find((row) => row.isDefault) || rows[0];
      if (preferred) {
        setSelectedAddressId(String(preferred.id));
        setForm((current) => ({ ...current, address: [preferred.address, preferred.city, preferred.postalCode].filter(Boolean).join(", "), city: preferred.city || current.city, lat: preferred.lat ?? current.lat, lng: preferred.lng ?? current.lng }));
      }
    }).catch(() => {});
    return () => { active = false; };
  }, []);
  const set = (key) => (event) => { if (key === "address" || key === "city") setSelectedAddressId(""); setForm((f) => ({ ...f, [key]: event.target.value })); };

  async function addPhotos(files) {
    setError("");
    if (photos.length + files.length > 3) return setError("You can attach up to three photos.");
    setPhotoBusy(true);
    try {
      const added = await Promise.all(files.map(filePayload));
      const total = [...photos, ...added].reduce((sum, photo) => sum + Math.floor(photo.dataBase64.length * 0.75), 0);
      if (total > 3_000_000) throw new Error("The combined photo size must be below 3 MB.");
      setPhotos((all) => [...all, ...added]);
    } catch (e) { setError(errorMessage(e)); }
    finally { setPhotoBusy(false); }
  }

  function submit(event) {
    event.preventDefault(); setError("");
    run(async () => {
      try {
        const hasCoordinates = form.lat !== null && form.lat !== undefined && form.lat !== "" && form.lng !== null && form.lng !== undefined && form.lng !== "";
        const body = { ...form, lat: hasCoordinates && Number.isFinite(Number(form.lat)) ? Number(form.lat) : undefined, lng: hasCoordinates && Number.isFinite(Number(form.lng)) ? Number(form.lng) : undefined, photos };
        if (body.lat === undefined || body.lng === undefined) { delete body.lat; delete body.lng; }
        const result = await api.post("/quote-requests", body);
        toast.success("Your repair request is live. Matching professionals can now send estimates.");
        onCreated(result.request);
      } catch (e) { setError(errorMessage(e)); }
    });
  }

  return (
    <form className="card workflow-form stack" onSubmit={submit}>
      <div className="row between top"><div><p className="eyebrow">CUSTOMER REQUEST</p><h2>Tell us what needs fixing</h2><p className="muted small">Add a few details and photos. Matching professionals can reply with estimates.</p></div><button type="button" className="icon-btn" aria-label="Close request form" onClick={onCancel}><Icon name="x"/></button></div>
      <div className="grid-2">
        <label>Service category<select required value={form.categorySlug} onChange={set("categorySlug")}><option value="">Choose a service</option>{categories.map((c) => <option key={c.slug} value={c.slug}>{c.icon} {c.name}</option>)}</select></label>
        <label>City or locality<input required minLength={2} maxLength={80} value={form.city} onChange={set("city")} placeholder="e.g. Kondapur, Hyderabad" /></label>
      </div>
      <label>What needs to be done?<input required minLength={5} maxLength={120} value={form.title} onChange={set("title")} placeholder="e.g. Repair a leaking kitchen sink" /></label>
      <label>Describe the issue<textarea required minLength={20} maxLength={2000} rows={4} value={form.description} onChange={set("description")} placeholder="Tell the professional what happened, when it started and anything important about access or materials." /></label>
      {savedAddresses.length > 0 && <label>Use a saved address<select value={selectedAddressId} onChange={(event) => {
        const selected = savedAddresses.find((row) => String(row.id) === event.target.value);
        setSelectedAddressId(event.target.value);
        setForm((current) => ({ ...current, address: selected ? [selected.address, selected.city, selected.postalCode].filter(Boolean).join(", ") : "", city: selected?.city || current.city, lat: selected?.lat ?? undefined, lng: selected?.lng ?? undefined }));
      }}><option value="">Enter a different address</option>{savedAddresses.map((row) => <option key={row.id} value={row.id}>{row.label} · {[row.city, row.postalCode].filter(Boolean).join(" ")}</option>)}</select></label>}
      <label>Service address<input required minLength={5} maxLength={255} value={form.address} onChange={set("address")} placeholder="House / flat, street, area and PIN code" /></label>
      <div className="quote-upload-zone"><div><b><Icon name="image-plus" size={17}/> Add repair photos</b><p className="muted tiny">Up to 3 photos · JPG, PNG or WebP · max 1.2 MB each</p></div><label className="btn btn-outline btn-sm">Choose photos<input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={photoBusy || photos.length >= 3} onChange={(e) => { addPhotos(Array.from(e.target.files || [])); e.target.value = ""; }} /></label></div>
      {photos.length > 0 && <div className="quote-photo-list">{photos.map((p, index) => <div className="quote-photo-item" key={`${p.filename}-${index}`}><span><Icon name="image" size={15}/> {p.filename}</span><button type="button" className="text-button danger-text" onClick={() => setPhotos((all) => all.filter((_, i) => i !== index))}>Remove</button></div>)}</div>}
      {photoBusy && <p className="muted small">Preparing photos…</p>}
      {error && <p className="alert error" role="alert">{error}</p>}
      <div className="row wrap"><button className="btn btn-accent" disabled={busy || photoBusy}>{busy ? "Publishing…" : "Publish request"} <Icon name="arrow-right" size={16}/></button><button type="button" className="btn btn-ghost" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}

function PhotoStrip({ photos = [] }) {
  if (!photos.length) return null;
  return <div className="quote-photo-strip">{photos.map((p) => <a key={p.id} href={p.dataUrl} target="_blank" rel="noreferrer"><img src={p.dataUrl} alt={p.filename || "Repair photo"}/></a>)}</div>;
}

export default function Quotes() {
  const { user } = useAuth();
  const isProvider = user?.role === "provider";
  useTitle(isProvider ? "Quote opportunities" : "Request a quote");
  const list = useGet("/quote-requests");
  const categories = useGet(isProvider ? null : "/categories");
  const toast = useToast();
  const [busy, run] = useAction();
  const [showForm, setShowForm] = useState(false);
  const [expandedId, setExpandedId] = useState(null);
  const [details, setDetails] = useState({});
  const [offer, setOffer] = useState({});
  const [offerOpen, setOfferOpen] = useState(null);
  const requests = list.data?.requests || [];

  async function openDetail(id) {
    if (expandedId === id) { setExpandedId(null); return; }
    setExpandedId(id);
    if (!details[id]) {
      try { const data = await api.get(`/quote-requests/${id}`); setDetails((d) => ({ ...d, [id]: data.request })); }
      catch (e) { toast.error(errorMessage(e)); setExpandedId(null); }
    }
  }
  function accept(requestId, quoteId) {
    run(async () => {
      try {
        const result = await api.post(`/quote-requests/${requestId}/quotes/${quoteId}/accept`);
        setDetails((d) => ({ ...d, [requestId]: result.request }));
        toast.success("Estimate accepted. You can now coordinate the visit with the professional.");
        list.reload();
      } catch (e) { toast.error(errorMessage(e)); }
    });
  }
  function cancelRequest(id) {
    run(async () => {
      try { const result = await api.post(`/quote-requests/${id}/cancel`); setDetails((d) => ({ ...d, [id]: result.request })); toast.success("Request cancelled."); list.reload(); }
      catch (e) { toast.error(errorMessage(e)); }
    });
  }
  function submitOffer(id) {
    const form = offer[id] || {};
    run(async () => {
      try {
        await api.post(`/quote-requests/${id}/quotes`, { amount: Number(form.amount), message: form.message, estimatedDays: Number(form.days || 1) });
        toast.success("Your estimate has been sent.");
        setOfferOpen(null); list.reload();
      } catch (e) { toast.error(errorMessage(e)); }
    });
  }

  return (
    <div className="workflow-page stack">
      <div className="page-head workflow-page-head"><div><p className="eyebrow">ESTIMATES WITHOUT THE GUESSWORK</p><h1>{isProvider ? "Quote opportunities" : "Repair quote requests"}</h1><p className="muted">{isProvider ? "Find matching local jobs and send a clear estimate before a customer books." : "Describe the job once, compare professional estimates and choose who to work with."}</p></div>{!isProvider && <button className="btn btn-accent" onClick={() => setShowForm((v) => !v)}><Icon name="plus" size={16}/>{showForm ? "Close form" : "New quote request"}</button>}</div>
      {!isProvider && showForm && <QuoteRequestForm categories={categories.data?.categories || []} onCancel={() => setShowForm(false)} onCreated={(request) => { setShowForm(false); list.reload(); setDetails((d) => ({ ...d, [request.id]: request })); setExpandedId(request.id); }} />}
      {list.loading && !list.data && <div className="card pad">Loading quote requests…</div>}
      {list.error && !list.data && <ErrorState message={list.error} onRetry={list.reload}/>}
      {list.data && !requests.length && <EmptyState icon="file-text" title={isProvider ? "No matching quote requests yet" : "No repair requests yet"} action={!isProvider && <button className="btn btn-accent" onClick={() => setShowForm(true)}>Create your first request</button>}>{isProvider ? (list.data.message || "Matching customer repair requests will appear here.") : "Create a request with photos to receive estimates from local professionals."}</EmptyState>}
      <div className="quote-request-list">
        {requests.map((r) => {
          const detail = details[r.id];
          const open = expandedId === r.id;
          return <article className="card quote-request-card" key={r.id}>
            <div className="quote-request-summary">
              <div className="quote-request-icon">{r.category?.icon || "🧰"}</div>
              <div className="grow min-w-0"><div className="row wrap tight"><span className="chip">{r.category?.name}</span><span className={`status-pill status-${r.status}`}>{r.status}</span></div><h3>{r.title}</h3><p className="muted small">{r.city} · {r.photoCount || 0} photos · {timeAgo(r.createdAt)}</p></div>
              <button className="btn btn-outline btn-sm" type="button" onClick={() => openDetail(r.id)}>{open ? "Hide details" : "View details"} <Icon name={open ? "chevron-up" : "chevron-down"} size={14}/></button>
            </div>
            {isProvider && r.ownQuote && <p className="small quote-own-status">Your estimate: <b>{money(r.ownQuote.amountMinor)}</b> · {r.ownQuote.status}</p>}
            {open && detail && <div className="quote-request-detail"><p>{detail.description}</p><p className="small muted"><Icon name="map-pin" size={14}/> {detail.address}</p><PhotoStrip photos={detail.photos}/>
              {!isProvider && <div className="quote-offers"><h4>Professional estimates ({detail.quotes?.length || 0})</h4>{!detail.quotes?.length && <p className="muted small">No estimates yet. We’ll notify you when a professional responds.</p>}{detail.quotes?.map((q) => <div className="quote-offer" key={q.id}><div className="grow"><b>{q.providerName}</b><p className="muted tiny">{q.providerCity} · {q.estimatedDays} day estimate{q.estimatedDays === 1 ? "" : "s"}</p><p className="small">{q.message}</p></div><div className="quote-offer-price"><b>{money(q.amountMinor)}</b><span className={`status-pill status-${q.status}`}>{q.status}</span>{q.status === "pending" && detail.status === "open" && <button className="btn btn-accent btn-sm" disabled={busy} onClick={() => accept(r.id, q.id)}>Accept estimate</button>}{q.status === "accepted" && <Link className="btn btn-outline btn-sm" to={`/providers/${q.providerId}`}>View professional</Link>}</div></div>)}</div>}
              {isProvider && !r.ownQuote && r.status === "open" && <div className="quote-send-panel">{offerOpen === r.id ? <div className="stack"><div className="grid-2"><label>Estimate total (₹)<input type="number" min="100" max="500000" step="0.01" value={offer[r.id]?.amount || ""} onChange={(e) => setOffer((o) => ({ ...o, [r.id]: { ...o[r.id], amount: e.target.value } }))}/></label><label>Estimated days<input type="number" min="1" max="365" value={offer[r.id]?.days || 1} onChange={(e) => setOffer((o) => ({ ...o, [r.id]: { ...o[r.id], days: e.target.value } }))}/></label></div><label>What does your estimate include?<textarea rows={3} minLength={10} maxLength={1200} value={offer[r.id]?.message || ""} onChange={(e) => setOffer((o) => ({ ...o, [r.id]: { ...o[r.id], message: e.target.value } }))} placeholder="Explain labour, materials, inspection or anything excluded."/></label><div className="row wrap"><button className="btn btn-accent btn-sm" disabled={busy || Number(offer[r.id]?.amount) < 100 || (offer[r.id]?.message || "").trim().length < 10} onClick={() => submitOffer(r.id)}>Send estimate</button><button className="btn btn-ghost btn-sm" onClick={() => setOfferOpen(null)}>Cancel</button></div></div> : <button className="btn btn-accent btn-sm" onClick={() => setOfferOpen(r.id)}>Send an estimate</button>}</div>}
              {isProvider && r.ownQuote && <p className="muted small">You have already responded to this request. Your estimate status is shown above.</p>}
            </div>}
            {!isProvider && r.status === "open" && <div className="quote-request-footer"><span className="muted tiny">You can cancel this request until an estimate is accepted.</span><button className="text-button danger-text" disabled={busy} onClick={() => cancelRequest(r.id)}>Cancel request</button></div>}
          </article>;
        })}
      </div>
    </div>
  );
}
