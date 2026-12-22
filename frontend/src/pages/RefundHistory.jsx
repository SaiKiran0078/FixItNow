import { Link, useParams } from "react-router-dom";
import { useGet, useTitle } from "../hooks/hooks.js";
import { money } from "../lib/format.js";
import Icon from "../components/Icon.jsx";
import { EmptyState, ErrorState } from "../components/States.jsx";

const titleFor = (value) => String(value || "").replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export default function RefundHistory() {
  const { id } = useParams();
  useTitle(`Refund history · Booking #${id}`);
  const result = useGet(`/bookings/${id}/refunds`);
  const refunds = result.data?.refunds || [];
  return <section className="stack operational-page">
    <div className="page-head"><div><p className="eyebrow">PAYMENT SUPPORT · BOOKING #{id}</p><h1>Refund history</h1><p className="muted">Review refund requests and operations updates for this booking.</p></div><Link className="btn btn-outline" to="/bookings"><Icon name="arrow-left" size={15}/> Bookings</Link></div>
    {result.loading && !result.data && <div className="card muted">Loading refund history…</div>}
    {result.error && !result.data && <ErrorState message={result.error} onRetry={result.reload}/>}
    {result.data && !refunds.length && <EmptyState icon="receipt" title="No refund requests">If the booking has an eligible captured payment, you can request a refund from your bookings page.</EmptyState>}
    <div className="operational-list">{refunds.map((refund) => <article className="card operational-card" key={refund.id}>
      <div className="row between wrap"><div><p className="eyebrow">REFUND REQUEST #{refund.id}</p><h2>{money(refund.amountMinor)}</h2></div><span className={`badge ${refund.status === "processed" ? "status-completed" : refund.status === "rejected" || refund.status === "failed" ? "status-cancelled" : "status-pending"}`}>{titleFor(refund.status)}</span></div>
      <p>{refund.reason}</p><p className="small muted">Submitted {refund.createdAt ? new Date(refund.createdAt).toLocaleString("en-IN") : "—"}</p>
      {refund.gatewayRefundId && <p className="tiny muted">Gateway reference: {refund.gatewayRefundId}</p>}
      {refund.externalReference && <p className="tiny muted">External reference: {refund.externalReference}</p>}
      {refund.adminNote && <div className="operational-note"><b>Operations note</b><p>{refund.adminNote}</p></div>}
      {refund.status === "processed" && <p className="small success-text"><Icon name="check-circle" size={14}/> Refund recorded as processed. Bank posting time may depend on the payment provider.</p>}
    </article>)}</div>
  </section>;
}
