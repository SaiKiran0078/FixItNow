import { Link } from "react-router-dom";
import { ErrorState, EmptyState } from "../components/States.jsx";
import { PageSkeleton } from "../components/Skeleton.jsx";
import { useGet, useTitle } from "../hooks/hooks.js";
import { money, pluralize } from "../lib/format.js";

const monthName = (key) => new Date(`${key}-01T00:00:00Z`).toLocaleDateString("en-IN", { month: "short", timeZone: "UTC" });

export default function Earnings() {
  useTitle("Earnings");
  const e = useGet("/providers/me/earnings");
  const payoutData = useGet("/providers/me/payouts");
  if (e.loading && !e.data) return <PageSkeleton />;
  if (e.error && !e.data) {
    return e.error.toLowerCase().includes("profile not found")
      ? <EmptyState icon="wallet" title="Set up your service first" action={<Link className="btn" to="/profile">Create profile</Link>}>Earnings appear once you complete jobs.</EmptyState>
      : <ErrorState message={e.error} onRetry={e.reload} />;
  }
  const d = e.data;
  const peak = Math.max(1, ...d.byMonth.map((m) => m.subtotalMinor));
  return (
    <>
      <div className="page-head"><div><h1>Earnings</h1><p className="muted">What you have billed on completed jobs. GST is collected on the invoice.</p></div></div>
      <div className="kpis">
        <div className="card kpi"><span className="label">Billed to date</span><b>{money(d.totals.subtotalMinor)}</b><span className="muted small">{pluralize(d.totals.jobs, "job")} · {pluralize(d.totals.hours, "hour")}</span></div>
        <div className="card kpi"><span className="label">This month</span><b>{money(d.thisMonthSubtotalMinor)}</b><span className="muted small">before GST</span></div>
        <div className="card kpi"><span className="label">Average job</span><b>{money(d.averageJobSubtotalMinor)}</b><span className="muted small">before GST</span></div>
        <div className="card kpi"><span className="label">Coming up</span><b>{money(d.upcoming.expectedSubtotalMinor)}</b><span className="muted small">{pluralize(d.upcoming.confirmedJobs, "confirmed job")} · {d.upcoming.pendingRequests} awaiting reply</span></div>
      </div>
      <section className="card">
        <h2>Last six months</h2>
        <div className="chart" role="img" aria-label={`Monthly billing: ${d.byMonth.map((m) => `${monthName(m.month)} ${money(m.subtotalMinor)}`).join(", ")}`}>
          {d.byMonth.map((m) => (
            <div key={m.month} className="chart-col">
              <span className="chart-val small">{m.subtotalMinor ? money(m.subtotalMinor) : ""}</span>
              <div className="chart-bar" style={{ height: `${Math.max(m.subtotalMinor ? 6 : 2, (m.subtotalMinor / peak) * 100)}%` }} />
              <span className="small muted">{monthName(m.month)}</span>
            </div>
          ))}
        </div>
        <table className="inv-table compact">
          <tbody>
            <tr><td>Subtotal</td><td className="num">{money(d.totals.subtotalMinor)}</td></tr>
            <tr><td>GST collected on invoices</td><td className="num">{money(d.totals.gstMinor)}</td></tr>
            <tr className="grand"><td>Total invoiced</td><td className="num">{money(d.totals.totalMinor)}</td></tr>
          </tbody>
        </table>
      </section>
      {d.upcoming.pendingRequests > 0 && <p className="alert info">You have {pluralize(d.upcoming.pendingRequests, "request")} waiting. <Link to="/bookings">Reply now</Link></p>}
      <section className="stack payout-section">
        <div className="page-head"><div><p className="eyebrow">SETTLEMENTS</p><h2>Professional payout ledger</h2><p className="muted">Payment settlement records associated with completed, captured bookings.</p></div></div>
        {payoutData.error && !payoutData.data && <ErrorState message={payoutData.error} onRetry={payoutData.reload}/>}
        {payoutData.loading && !payoutData.data && <div className="card muted">Loading payout records…</div>}
        {payoutData.data && <>
          <div className="kpis payout-kpis">
            <div className="card kpi"><span className="label">Eligible</span><b>{money(payoutData.data.totals.eligibleMinor || 0)}</b></div>
            <div className="card kpi"><span className="label">Approved</span><b>{money(payoutData.data.totals.approvedMinor || 0)}</b></div>
            <div className="card kpi"><span className="label">Recorded paid</span><b>{money(payoutData.data.totals.paidMinor || 0)}</b></div>
            <div className="card kpi"><span className="label">On hold</span><b>{money(payoutData.data.totals.heldMinor || 0)}</b></div>
          </div>
          <div className="alert info">These are platform settlement records. A “paid” status means operations recorded an external transfer reference; this page does not initiate a bank transfer.</div>
          {!payoutData.data.payouts.length ? <EmptyState icon="wallet" title="No payout records yet">Payout records appear after a captured customer payment. Eligibility depends on booking completion and any outstanding refund review.</EmptyState> : <div className="table-scroll card"><table className="inv-table"><thead><tr><th>Booking</th><th>Service subtotal</th><th>Platform fee</th><th>Net amount</th><th>Status</th><th>Transfer reference</th></tr></thead><tbody>{payoutData.data.payouts.map((p) => <tr key={p.id}><td>#{p.bookingId}<br/><span className="muted tiny">{p.date}</span></td><td>{money(p.grossMinor)}</td><td>{money(p.commissionMinor)}</td><td><b>{money(p.netMinor)}</b></td><td><span className={`badge ${p.status === "paid" ? "status-completed" : p.status === "failed" ? "status-cancelled" : "status-pending"}`}>{p.status}</span></td><td className="tiny">{p.transferReference || "Not recorded"}</td></tr>)}</tbody></table></div>}
        </>}
      </section>
    </>
  );
}
