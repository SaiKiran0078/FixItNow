import { Link } from "react-router-dom";
import { useGet, useTitle } from "../hooks/hooks.js";
import { formatDate } from "../lib/format.js";
import Icon from "../components/Icon.jsx";
import { EmptyState, ErrorState } from "../components/States.jsx";

const titleFor = (value) => String(value || "").replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export default function Disputes() {
  useTitle("Support cases");
  const result = useGet("/disputes");
  const cases = result.data?.disputes || [];
  return <section className="stack operational-page">
    <div className="page-head"><div><p className="eyebrow">CUSTOMER SUPPORT</p><h1>My support cases</h1><p className="muted">Track issues raised about your FixItNow bookings and read operations updates.</p></div><Link className="btn btn-outline" to="/bookings"><Icon name="arrow-left" size={15}/> My bookings</Link></div>
    {result.loading && !result.data && <div className="card muted">Loading support cases…</div>}
    {result.error && !result.data && <ErrorState message={result.error} onRetry={result.reload}/>}
    {result.data && !cases.length && <EmptyState icon="life-buoy" title="No support cases yet">If something goes wrong with a confirmed or completed booking, you can open a case from that booking.</EmptyState>}
    <div className="operational-list">{cases.map((item) => <article className="card operational-card" key={item.id}>
      <div className="row between wrap"><div><p className="eyebrow">CASE #{item.id} · BOOKING #{item.bookingId}</p><h3>{titleFor(item.reason)}</h3></div><span className={`badge ${["resolved_customer", "resolved_provider", "closed"].includes(item.status) ? "status-completed" : "status-pending"}`}>{titleFor(item.status)}</span></div>
      <p>{item.description}</p><div className="row between wrap small muted"><span>Opened by {item.openedBy || "you"}</span><span>{formatDate(item.createdAt)}</span></div>
      {item.resolutionNote && <div className="operational-note"><b>Operations update</b><p>{item.resolutionNote}</p></div>}
      <div className="row wrap"><Link className="btn btn-outline btn-sm" to={`/bookings/${item.bookingId}/track`}>View booking</Link></div>
    </article>)}</div>
  </section>;
}
