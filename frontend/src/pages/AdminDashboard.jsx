import { useCallback, useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useTitle } from "../hooks/hooks.js";
import Icon from "../components/Icon.jsx";
import { money } from "../lib/format.js";
import ConfirmDialog from "../components/ConfirmDialog.jsx";

const KPI = [
  ["customers", "Customers", "users"], ["professionals", "Professionals", "wrench"],
  ["activeProfessionals", "Active professionals", "badge-check"], ["suspendedAccounts", "Suspended accounts", "user-x"],
  ["bookings", "Total bookings", "calendar"], ["pendingBookings", "Pending bookings", "clock"],
  ["confirmedBookings", "Confirmed", "calendar-check"], ["completedBookings", "Completed", "check-circle"],
  ["openQuoteRequests", "Open quote requests", "file-text"], ["pendingVerifications", "Pending verification", "shield-check"],
  ["openDisputes", "Open disputes", "life-buoy"], ["pendingRefunds", "Pending refunds", "undo-2"],
  ["eligiblePayouts", "Eligible payouts", "wallet"],
];
const TABS = [["overview", "Overview"], ["bookings", "Bookings"], ["users", "Users"], ["disputes", "Disputes"], ["refunds", "Refunds"], ["payouts", "Payouts"], ["audit", "Audit log"]];
const FILTERS = {
  bookings: ["", "pending", "confirmed", "completed", "cancelled", "rejected", "expired"],
  disputes: ["", "open", "under_review", "resolved_customer", "resolved_provider", "closed"],
  refunds: ["", "requested", "approved", "processing", "processed", "rejected", "failed"],
  payouts: ["", "held", "eligible", "approved", "paid", "failed"],
};
function exportCsv(filename, rows) {
  if (!rows?.length) return;
  const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))];
  const cell = (value) => {
    let raw = value == null ? "" : String(value);
    if (/^[=+@\-\t\r]/.test(raw)) raw = `'${raw}`;
    return `"${raw.replaceAll('"', '""')}"`;
  };
  const content = [columns.map(cell).join(","), ...rows.map((row) => columns.map((key) => cell(row[key])).join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob(["\ufeff", content], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = filename; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function AdminDashboard() {
  useTitle("Operations dashboard");
  const [token, setToken] = useState("");
  const [data, setData] = useState(null);
  const [tab, setTab] = useState("overview");
  const [section, setSection] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [userRole, setUserRole] = useState("");
  const [userStatus, setUserStatus] = useState("");
  const [filters, setFilters] = useState({ bookings: "", disputes: "", refunds: "", payouts: "" });
  const [notes, setNotes] = useState({});
  const [refs, setRefs] = useState({});
  const [pendingConfirm, setPendingConfirm] = useState(null);
  const [successMessage, setSuccessMessage] = useState("");

  const adminRequest = useCallback((path, options = {}) => api.request(path, { ...options, headers: { ...(options.headers || {}), "X-Admin-Token": token.trim() } }), [token]);

  async function loadDashboard(event) {
    event?.preventDefault(); setBusy(true); setError("");
    try {
      const result = await adminRequest("/admin/dashboard");
      setData(result); setTab("overview"); setSection({});
    } catch (e) { setData(null); setError(errorMessage(e)); }
    finally { setBusy(false); }
  }

  async function loadTab(next = tab, search = query, activeFilters = filters) {
    if (!token.trim()) return;
    const queryString = (values) => {
      const params = new URLSearchParams();
      Object.entries(values).forEach(([key, value]) => {
        if (value !== undefined && value !== null && String(value).trim()) params.set(key, String(value).trim());
      });
      const encoded = params.toString();
      return encoded ? `?${encoded}` : "";
    };
    const endpoints = {
      bookings: [`/admin/bookings${queryString({ status: activeFilters.bookings })}`, "bookings"],
      users: [`/admin/users${queryString({ q: search, role: userRole, status: userStatus })}`, "users"],
      disputes: [`/admin/disputes${queryString({ status: activeFilters.disputes })}`, "disputes"],
      refunds: [`/admin/refunds${queryString({ status: activeFilters.refunds })}`, "refunds"],
      payouts: [`/admin/payouts${queryString({ status: activeFilters.payouts })}`, "payouts"],
    };
    if (next === "overview") {
      const result = await adminRequest("/admin/dashboard"); setData(result); return;
    }
    if (next === "audit") {
      const result = await adminRequest("/admin/dashboard"); setSection((s) => ({ ...s, audit: result.events || [] })); return;
    }
    const [path, key] = endpoints[next];
    const result = await adminRequest(path);
    setSection((s) => ({ ...s, [key]: result[key] || [] }));
  }

  async function chooseTab(next) {
    setTab(next); setError(""); setBusy(true);
    try { await loadTab(next); }
    catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }

  async function action(path, method, body, success, reload = tab) {
    setBusy(true); setError(""); setSuccessMessage("");
    try {
      await adminRequest(path, { method, body });
      const result = await adminRequest("/admin/dashboard"); setData(result);
      await loadTab(reload);
      setNotes((old) => ({ ...old }));
      setError("");
      setSuccessMessage(success || "The operation was completed.");
      return true;
    } catch (e) { setError(errorMessage(e)); return false; }
    finally { setBusy(false); }
  }

  const users = section.users || [];
  const bookings = section.bookings || [];
  const disputes = section.disputes || [];
  const refunds = section.refunds || [];
  const payouts = section.payouts || [];
  const audits = section.audit || data?.events || [];

  return <section className="stack admin-page">
    <div className="page-head"><div><p className="eyebrow">RESTRICTED OPERATIONS Â· FIXITNOW 3.1</p><h1>Marketplace operations</h1><p className="muted">Manage accounts, bookings, disputes, refunds and professional settlement records.</p></div></div>
    {!data && <form className="card stack narrow" onSubmit={loadDashboard}><div className="row"><Icon name="shield-check" size={22}/><div><b>Administrator access</b><p className="muted tiny">Enter the configured ADMIN_DASHBOARD_TOKEN. It is held only in this page's memory.</p></div></div><label>Admin access token<input type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} required minLength={32}/></label>{error && <div className="alert error" role="alert">{error}</div>}<button className="btn btn-accent self-start" disabled={busy || token.length < 32}>{busy ? "Checkingâ€¦" : "Open operations"}</button></form>}
    {data && <>
      <div className="row between wrap"><p className="muted small">Live database records Â· real totals, not demo metrics Â· sensitive actions are recorded in the audit log.</p><div className="row wrap"><button className="btn btn-outline btn-sm" onClick={() => exportCsv(`fixitnow-${tab}-${new Date().toISOString().slice(0,10)}.csv`, ({overview: data.bookings || [], bookings, users, disputes, refunds, payouts, audit: audits})[tab] || [])}><Icon name="download" size={14}/> Export CSV</button><button className="btn btn-outline btn-sm" onClick={() => loadDashboard()} disabled={busy}><Icon name="refresh-cw" size={14}/> Refresh data</button></div></div>
      <div className="admin-tabs" role="tablist" aria-label="Administration sections">{TABS.map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? "active" : ""} onClick={() => chooseTab(id)}>{label}</button>)}</div>
      {error && <div className="alert error" role="alert">{error}</div>}
      {successMessage && <div className="alert success" role="status">{successMessage}</div>}
      {tab === "overview" && <>
        <div className="admin-kpis">{KPI.map(([key, label, icon]) => <article className="card kpi" key={key}><span className="row tight muted small"><Icon name={icon} size={15}/>{label}</span><b>{Number(data.overview[key] || 0).toLocaleString("en-IN")}</b></article>)}</div>
        <div className="admin-finance-grid">
          <article className="card"><span className="label">Completed billed value</span><b>{money(data.overview.completedBilledMinor || 0)}</b><p className="muted tiny">Labour subtotal before GST. Not net platform revenue.</p></article>
          <article className="card"><span className="label">Captured payments</span><b>{money(data.overview.capturedPaymentsMinor || 0)}</b><p className="muted tiny">Payment gateway captured/refunded records.</p></article>
          <article className="card"><span className="label">Processed refunds</span><b>{money(data.overview.processedRefundsMinor || 0)}</b><p className="muted tiny">Includes gateway and externally recorded refunds.</p></article>
          <article className="card"><span className="label">Recorded professional payouts</span><b>{money(data.overview.paidPayoutsMinor || 0)}</b><p className="muted tiny">External transfers marked paid with a reference.</p></article>
        </div>
        <div className="row between wrap"><div><h2>Verification queue</h2><p className="muted tiny">{data.overview.pendingVerifications || 0} professional submissions awaiting review.</p></div><a className="btn btn-outline btn-sm" href="/internal/verification-review">Open verification review <Icon name="arrow-up-right" size={14}/></a></div><div className="card stack"><h2>Recent bookings</h2>{!data.bookings?.length ? <p className="muted">No bookings recorded yet.</p> : <div className="table-scroll"><table className="inv-table"><thead><tr><th>Booking</th><th>Customer</th><th>Professional</th><th>Service</th><th>Date</th><th>Status</th></tr></thead><tbody>{data.bookings.map((b) => <tr key={b.id}><td>#{b.id}</td><td>{b.customer}</td><td>{b.professional}</td><td>{b.category}</td><td>{b.date}</td><td><span className={`badge status-${b.status}`}>{b.status}</span></td></tr>)}</tbody></table></div>}</div>
      </>}
      {tab === "bookings" && <div className="card stack"><div className="row between wrap"><h2>Bookings</h2><div className="row wrap"><select aria-label="Filter booking status" value={filters.bookings} onChange={(e) => { const next = { ...filters, bookings: e.target.value }; setFilters(next); loadTab("bookings", query, next); }}><option value="">All booking statuses</option>{FILTERS.bookings.slice(1).map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}</select><span className="chip">{bookings.length} records</span></div></div>{!bookings.length ? <p className="muted">No bookings found.</p> : <div className="table-scroll"><table className="inv-table"><thead><tr><th>Booking</th><th>Customer</th><th>Professional</th><th>Service</th><th>Date</th><th>Status</th><th>Operations</th></tr></thead><tbody>{bookings.map((b) => <tr key={b.id}><td>#{b.id}</td><td>{b.customer}</td><td>{b.professional}</td><td>{b.category}</td><td>{b.date}</td><td>{b.status}</td><td>{["pending", "confirmed"].includes(b.status) ? <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => setPendingConfirm({ title: `Cancel booking #${b.id}?`, message: "This cancels the booking and releases its reserved time slot. Any captured payment still requires a separate refund review.", confirmLabel: "Cancel booking", danger: true, path: `/admin/bookings/${b.id}/cancel`, method: "POST", success: "Booking cancelled and its slot released." })}>Cancel booking</button> : <span className="muted tiny">No action</span>}</td></tr>)}</tbody></table></div>}</div>}
      {tab === "users" && <div className="card stack"><div className="row between wrap"><h2>Account management</h2><form className="row wrap" onSubmit={(e) => { e.preventDefault(); loadTab("users", query); }}><input aria-label="Search accounts" placeholder="Name or email" value={query} onChange={(e) => setQuery(e.target.value)}/><select aria-label="Filter role" value={userRole} onChange={(e) => setUserRole(e.target.value)}><option value="">All roles</option><option value="customer">Customers</option><option value="provider">Professionals</option></select><select aria-label="Filter account status" value={userStatus} onChange={(e) => setUserStatus(e.target.value)}><option value="">All statuses</option><option value="active">Active</option><option value="suspended">Suspended</option></select><button className="btn btn-outline btn-sm" disabled={busy}>Apply filters</button></form></div>{!users.length ? <p className="muted">No matching accounts.</p> : <div className="table-scroll"><table className="inv-table"><thead><tr><th>Account</th><th>Email</th><th>Role</th><th>Status</th><th>Created</th><th>Action</th></tr></thead><tbody>{users.map((u) => <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{u.role}</td><td><span className={`badge ${u.status === "suspended" ? "status-cancelled" : "status-completed"}`}>{u.status}</span></td><td>{String(u.createdAt || "").slice(0, 10)}</td><td><button className={`btn btn-sm ${u.status === "suspended" ? "btn-accent" : "btn-outline"}`} disabled={busy} onClick={() => setPendingConfirm({ title: `${u.status === "suspended" ? "Reactivate" : "Suspend"} ${u.name}?`, message: u.status === "suspended" ? "This restores sign-in and marketplace access." : "This blocks sign-in and removes a professional from customer discovery. Provide an audit reason.", confirmLabel: u.status === "suspended" ? "Reactivate account" : "Suspend account", danger: u.status !== "suspended", path: `/admin/users/${u.id}/status`, method: "PATCH", body: u.status === "suspended" ? { status: "active" } : { status: "suspended" }, success: u.status === "suspended" ? "Account reactivated." : "Account suspended." })}>{u.status === "suspended" ? "Reactivate" : "Suspend"}</button></td></tr>)}</tbody></table></div>}</div>}
      {tab === "disputes" && <div className="stack"><div className="row between wrap"><h2>Dispute resolution</h2><div className="row wrap"><select aria-label="Filter dispute status" value={filters.disputes} onChange={(e) => { const next = { ...filters, disputes: e.target.value }; setFilters(next); loadTab("disputes", query, next); }}><option value="">All case statuses</option>{FILTERS.disputes.slice(1).map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}</select><span className="chip">{disputes.length} cases</span></div></div>{!disputes.length ? <div className="card muted">No dispute cases found.</div> : disputes.map((d) => <article className="card stack" key={d.id}><div className="row between wrap"><div><p className="eyebrow">CASE #{d.id} Â· BOOKING #{d.bookingId}</p><h3>{d.reason.replaceAll("_", " ")}</h3></div><span className="badge">{d.status.replaceAll("_", " ")}</span></div><p className="small">{d.description}</p><p className="muted tiny">Customer: {d.customerName} Â· Professional: {d.providerName} Â· Opened by {d.openedBy}</p>{d.resolutionNote && <p className="note-text">{d.resolutionNote}</p>}{!["resolved_customer", "resolved_provider", "closed"].includes(d.status) && <><label>Resolution / investigation note<textarea rows={2} maxLength={1000} value={notes[`dispute-${d.id}`] || ""} onChange={(e) => setNotes((v) => ({ ...v, [`dispute-${d.id}`]: e.target.value }))} placeholder="Record what was reviewed and the next action."/></label><div className="row wrap"><button className="btn btn-outline btn-sm" disabled={busy} onClick={() => action(`/admin/disputes/${d.id}`, "PATCH", { status: "under_review", resolutionNote: notes[`dispute-${d.id}`] || "Under review by operations." })}>Mark reviewing</button><button className="btn btn-sm" disabled={busy || !(notes[`dispute-${d.id}`] || "").trim()} onClick={() => action(`/admin/disputes/${d.id}`, "PATCH", { status: "resolved_customer", resolutionNote: notes[`dispute-${d.id}`] })}>Resolve for customer</button><button className="btn btn-outline btn-sm" disabled={busy || !(notes[`dispute-${d.id}`] || "").trim()} onClick={() => action(`/admin/disputes/${d.id}`, "PATCH", { status: "resolved_provider", resolutionNote: notes[`dispute-${d.id}`] })}>Resolve for professional</button><button className="btn btn-ghost btn-sm" disabled={busy || !(notes[`dispute-${d.id}`] || "").trim()} onClick={() => action(`/admin/disputes/${d.id}`, "PATCH", { status: "closed", resolutionNote: notes[`dispute-${d.id}`] })}>Close case</button></div></>}</article>)}</div>}
      {tab === "refunds" && <div className="stack"><div className="row between wrap"><h2>Refund management</h2><div className="row wrap"><select aria-label="Filter refund status" value={filters.refunds} onChange={(e) => { const next = { ...filters, refunds: e.target.value }; setFilters(next); loadTab("refunds", query, next); }}><option value="">All refund statuses</option>{FILTERS.refunds.slice(1).map((status) => <option key={status} value={status}>{status}</option>)}</select><span className="chip">{refunds.length} requests</span></div></div>{!refunds.length ? <div className="card muted">No refund requests found.</div> : refunds.map((r) => <article className="card stack" key={r.id}><div className="row between wrap"><div><p className="eyebrow">REFUND #{r.id} Â· BOOKING #{r.bookingId}</p><h3>{money(r.amountMinor)}</h3></div><span className="badge">{r.status}</span></div><p className="small">{r.reason}</p><p className="muted tiny">Customer: {r.customer} Â· Booking: {r.bookingStatus} Â· Gateway refund: {r.gatewayRefundId || "Not initiated"}</p>{r.adminNote && <p className="note-text">{r.adminNote}</p>}{r.status === "requested" && <div className="row wrap"><button className="btn btn-sm" disabled={busy} onClick={() => action(`/admin/refunds/${r.id}`, "PATCH", { action: "approve", note: "Approved after operations review." })}>Approve</button><button className="btn btn-outline btn-sm" disabled={busy} onClick={() => action(`/admin/refunds/${r.id}`, "PATCH", { action: "reject", note: "Rejected after operations review." })}>Reject</button></div>}{r.status === "approved" && <div className="stack"><button className="btn btn-accent self-start" disabled={busy} onClick={() => action(`/admin/refunds/${r.id}/process`, "POST", undefined, "Refund submitted to Razorpay")}>Process through Razorpay</button><div className="grid-2"><label>External refund reference<input value={refs[r.id] || ""} onChange={(e) => setRefs((v) => ({ ...v, [r.id]: e.target.value }))} placeholder="Bank / gateway reference"/></label><button className="btn btn-outline self-end" disabled={busy || !(refs[r.id] || "").trim()} onClick={() => action(`/admin/refunds/${r.id}`, "PATCH", { action: "record_external", externalReference: refs[r.id], note: "Administrator recorded an external refund. Verify the external settlement before using this action." })}>Record external refund</button></div></div>}</article>)}</div>}
      {tab === "payouts" && <div className="stack"><div className="row between wrap"><h2>Professional payout ledger</h2><div className="row wrap"><select aria-label="Filter payout status" value={filters.payouts} onChange={(e) => { const next = { ...filters, payouts: e.target.value }; setFilters(next); loadTab("payouts", query, next); }}><option value="">All payout statuses</option>{FILTERS.payouts.slice(1).map((status) => <option key={status} value={status}>{status}</option>)}</select><span className="chip">{payouts.length} records</span></div></div><p className="alert info">Payout rows are internal reconciliation records. Marking a payout paid records an external bank transfer reference; it does not send money. Razorpay Route transfers require separate linked-account onboarding.</p>{!payouts.length ? <div className="card muted">No captured payments have generated payout records yet.</div> : payouts.map((p) => <article className="card stack" key={p.id}><div className="row between wrap"><div><p className="eyebrow">PAYOUT #{p.id} Â· BOOKING #{p.bookingId}</p><h3>{p.provider}</h3><p className="muted tiny">{p.providerEmail} Â· {p.date}</p></div><span className="badge">{p.status}</span></div><div className="admin-finance-grid three"><div><span className="muted tiny">Service subtotal</span><b>{money(p.grossMinor)}</b></div><div><span className="muted tiny">Platform commission</span><b>{money(p.commissionMinor)}</b></div><div><span className="muted tiny">Professional net</span><b>{money(p.netMinor)}</b></div></div>{p.transferReference && <p className="muted tiny">Transfer reference: {p.transferReference}</p>}{["eligible", "approved", "held"].includes(p.status) && <div className="row wrap">{p.status === "eligible" && <button className="btn btn-sm" disabled={busy} onClick={() => action(`/admin/payouts/${p.id}`, "PATCH", { action: "approve", note: "Approved for external settlement." })}>Approve payout</button>}{p.status === "approved" && <><label className="payout-ref">Transfer reference<input value={refs[p.id] || ""} onChange={(e) => setRefs((v) => ({ ...v, [p.id]: e.target.value }))} placeholder="UTR / settlement ID"/></label><button className="btn btn-sm" disabled={busy || !(refs[p.id] || "").trim()} onClick={() => action(`/admin/payouts/${p.id}`, "PATCH", { action: "mark_paid", transferReference: refs[p.id], note: "External bank transfer recorded by operations." })}>Record as paid</button><button className="btn btn-outline btn-sm" disabled={busy} onClick={() => action(`/admin/payouts/${p.id}`, "PATCH", { action: "mark_failed", note: "External transfer failed; review and retry manually." })}>Mark failed</button></>}{p.status === "held" && <button className="btn btn-outline btn-sm" disabled={busy} onClick={() => action(`/admin/payouts/${p.id}`, "PATCH", { action: "release", note: "Hold cleared after operations review." })}>Release hold</button>}{p.status === "failed" && <button className="btn btn-outline btn-sm" disabled={busy} onClick={() => action(`/admin/payouts/${p.id}`, "PATCH", { action: "retry", note: "Failed transfer reviewed and returned to eligible queue." })}>Retry payout review</button>}</div>}</article>)}</div>}
      {tab === "audit" && <div className="card stack"><h2>Admin audit trail</h2>{!audits.length ? <p className="muted">No admin actions recorded yet.</p> : audits.map((event) => <div className="row between wrap audit-event" key={event.id}><div><b>{event.action}</b><p className="muted tiny">{event.subjectType} {event.subjectId || ""} Â· {event.note || "No note"}</p></div><span className="muted tiny">{new Date(event.createdAt).toLocaleString("en-IN")}</span></div>)}</div>}
      <div className="row end"><button className="btn btn-ghost btn-sm" onClick={() => { setData(null); setSection({}); setToken(""); setSuccessMessage(""); }}>Lock operations dashboard</button></div>
      <ConfirmDialog open={Boolean(pendingConfirm)} title={pendingConfirm?.title || "Confirm operation"} message={pendingConfirm?.message} confirmLabel={pendingConfirm?.confirmLabel || "Continue"} danger={pendingConfirm?.danger} askReason={Boolean(pendingConfirm?.danger)} reasonLabel="Reason for audit log" busy={busy} onCancel={() => setPendingConfirm(null)} onConfirm={(reason) => { const op = pendingConfirm; setPendingConfirm(null); const body = { ...(op?.body || {}) }; if (op?.danger) body.reason = reason || "Operations action after account/booking review."; action(op.path, op.method, body, op.success); }} />
    </>}
  </section>;
}
