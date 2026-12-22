import { useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useToast } from "../context/toast.jsx";
import { useTitle } from "../hooks/hooks.js";
import Icon from "../components/Icon.jsx";
import { EmptyState } from "../components/States.jsx";

const BLANK = { label: "Home", address: "", city: "", postalCode: "", landmark: "", lat: "", lng: "", isDefault: false };
export default function Addresses() {
  useTitle("Saved addresses");
  const toast = useToast();
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(BLANK);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function load() { try { const data = await api.get("/addresses"); setRows(data.addresses || []); setError(""); } catch (e) { setError(errorMessage(e)); } }
  useEffect(() => { load(); }, []);
  function update(key, value) { setForm((old) => ({ ...old, [key]: value })); }
  function edit(row) { setEditing(row.id); setForm({ ...row, lat: row.lat ?? "", lng: row.lng ?? "" }); }
  function reset() { setEditing(null); setForm(BLANK); }
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError("");
    const hasCoords = form.lat !== "" && form.lng !== "" && form.lat !== null && form.lng !== null;
    const body = { ...form, lat: hasCoords ? Number(form.lat) : undefined, lng: hasCoords ? Number(form.lng) : undefined };
    if (!hasCoords) { delete body.lat; delete body.lng; }
    try { await (editing ? api.put(`/addresses/${editing}`, body) : api.post("/addresses", body)); toast.success(editing ? "Address updated." : "Address saved."); reset(); await load(); }
    catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }
  async function remove(id) { if (!window.confirm("Delete this saved address?")) return; try { await api.del(`/addresses/${id}`); toast.success("Address deleted."); await load(); } catch (e) { toast.error(errorMessage(e)); } }
  async function makeDefault(row) { try { await api.put(`/addresses/${row.id}`, { ...row, isDefault: true }); await load(); toast.success("Default address updated."); } catch (e) { toast.error(errorMessage(e)); } }
  return <section className="stack narrow addresses-page">
    <div className="page-head"><div><p className="eyebrow">SERVICE LOCATIONS</p><h1>Saved addresses</h1><p className="muted">Store home, office or family addresses to make booking quicker.</p></div></div>
    {error && <div className="alert error" role="alert">{error}</div>}
    {rows.length === 0 && <EmptyState icon="map-pin" title="No saved addresses yet">Add a service location you use regularly.</EmptyState>}
    <div className="stack">{rows.map((row) => <article className="card saved-address" key={row.id}><div className="row between"><div className="row"><span className="address-icon"><Icon name="map-pin"/></span><div><b>{row.label}</b>{row.isDefault && <span className="badge status-confirmed">Default</span>}</div></div><div className="row"><button className="btn btn-ghost btn-sm" onClick={() => edit(row)}>Edit</button><button className="btn btn-ghost btn-sm danger-text" onClick={() => remove(row.id)}>Delete</button></div></div><p>{row.address}</p><p className="muted small">{row.city}{row.postalCode ? ` · ${row.postalCode}` : ""}{row.landmark ? ` · Near ${row.landmark}` : ""}</p>{!row.isDefault && <button className="text-button" onClick={() => makeDefault(row)}>Make default</button>}</article>)}</div>
    <form className="card stack" onSubmit={submit}><div className="row between"><h2>{editing ? "Edit address" : "Add an address"}</h2>{editing && <button type="button" className="btn btn-ghost btn-sm" onClick={reset}>Cancel edit</button>}</div>
      <div className="grid-2"><label>Label<select value={form.label} onChange={(e) => update("label", e.target.value)}><option>Home</option><option>Office</option><option>Family</option><option>Rental</option><option>Other</option></select></label><label>City / locality<input required maxLength={100} value={form.city} onChange={(e) => update("city", e.target.value)} placeholder="Kondapur, Hyderabad"/></label></div>
      <label>Full address<input required minLength={5} maxLength={255} value={form.address} onChange={(e) => update("address", e.target.value)} placeholder="Flat, building, street and area"/></label>
      <div className="grid-2"><label>PIN code<input maxLength={12} value={form.postalCode} onChange={(e) => update("postalCode", e.target.value)} /></label><label>Landmark<input maxLength={120} value={form.landmark} onChange={(e) => update("landmark", e.target.value)} /></label></div>
      <div className="grid-2"><label>Latitude (optional)<input type="number" step="any" min="-90" max="90" value={form.lat} onChange={(e) => update("lat", e.target.value)} /></label><label>Longitude (optional)<input type="number" step="any" min="-180" max="180" value={form.lng} onChange={(e) => update("lng", e.target.value)} /></label></div>
      <label className="check"><input type="checkbox" checked={Boolean(form.isDefault)} onChange={(e) => update("isDefault", e.target.checked)}/> Make this my default service address</label>
      <button className="btn btn-accent self-start" disabled={busy}>{busy ? "Saving…" : editing ? "Update address" : "Save address"}</button>
    </form>
  </section>;
}
