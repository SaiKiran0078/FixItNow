import { useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useTitle } from "../hooks/hooks.js";
import Icon from "../components/Icon.jsx";

/** Reviewer console. The token lives only in component memory and is never persisted in browser storage. */
export default function VerificationReview() {
  useTitle("Verification review");
  const [token, setToken] = useState("");
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [notes, setNotes] = useState({});

  async function load(event) {
    event?.preventDefault(); setBusy(true); setError("");
    try {
      const data = await api.request("/admin/verifications/pending", { headers: { "X-Review-Token": token } });
      setItems(data.verifications || []); setLoaded(true);
    } catch (e) { setError(errorMessage(e)); setItems([]); setLoaded(false); }
    finally { setBusy(false); }
  }
  async function review(item, status) {
    setBusy(true); setError("");
    try {
      await api.request(`/admin/verifications/${item.id}`, { method: "PATCH", headers: { "X-Review-Token": token }, body: { status, reviewNote: notes[item.id]?.trim() || undefined } });
      setItems((all) => all.filter((v) => v.id !== item.id));
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }

  return <div className="workflow-page stack">
    <div className="page-head"><div><p className="eyebrow">INTERNAL REVIEW TOOL</p><h1>Professional verification queue</h1><p className="muted">Review submitted credentials and approve a public badge only after completing the verification checks.</p></div><span className="verification-state"><Icon name="lock" size={14}/> Reviewer access</span></div>
    <form className="card stack" onSubmit={load}>
      <label>Reviewer access token<input type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Enter ADMIN_REVIEW_TOKEN" required/></label>
      <div className="row wrap"><button className="btn btn-accent" disabled={busy || token.length < 32}>{busy ? "Loading…" : "Open pending reviews"}</button><span className="tiny muted">Token stays in memory for this page only. Use HTTPS in production.</span></div>
      {error && <p className="alert error" role="alert">{error}</p>}
    </form>
    {loaded && <div className="stack"><div className="row between"><h2>Pending submissions</h2><span className="chip">{items.length} pending</span></div>
      {!items.length && <div className="card pad muted">The review queue is clear.</div>}
      {items.map((item) => <article className="card verification-review-card stack" key={item.id}>
        <div className="row between wrap"><div><p className="eyebrow">{item.category} · {item.providerCity}</p><h3>{item.providerName}</h3><p className="muted small">{item.providerEmail}</p></div><span className="verification-state state-pending">Pending review</span></div>
        <div className="grid-2"><div><span className="muted tiny">Identity document</span><b>{item.identityDocumentType?.replaceAll("_", " ")}</b></div><div><span className="muted tiny">Name on document</span><b>{item.identityName}</b></div><div><span className="muted tiny">Trade qualification</span><b>{item.certificateTitle || "Not supplied"}</b></div><div><span className="muted tiny">Issuer</span><b>{item.certificateIssuer || "Not supplied"}</b></div><div><span className="muted tiny">Experience</span><b>{item.experienceYears} years</b></div><div><span className="muted tiny">Portfolio</span>{item.portfolioUrl ? <a href={item.portfolioUrl} target="_blank" rel="noreferrer">Open portfolio</a> : <b>Not supplied</b>}</div></div>
        <label>Review note (required when rejecting)<textarea rows={2} maxLength={500} value={notes[item.id] || ""} onChange={(e) => setNotes((n) => ({ ...n, [item.id]: e.target.value }))} placeholder="Record the checks completed or what needs correction."/></label>
        <div className="row wrap"><button className="btn btn-accent" disabled={busy} onClick={() => review(item, "verified")}><Icon name="shield-check" size={15}/> Approve verified</button><button className="btn btn-outline" disabled={busy || !(notes[item.id] || "").trim()} onClick={() => review(item, "rejected")}>Reject / request changes</button></div>
        <p className="tiny muted">Do not approve from name and certificate claims alone. Complete the identity and credential check through your organisation’s secure review process. FixItNow does not store ID scans.</p>
      </article>)}
    </div>}
  </div>;
}
