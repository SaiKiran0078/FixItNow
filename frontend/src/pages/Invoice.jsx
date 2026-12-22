import { Link, useParams } from "react-router-dom";
import { EmptyState } from "../components/States.jsx";
import { PageSkeleton } from "../components/Skeleton.jsx";
import Icon from "../components/Icon.jsx";
import { useGet, useTitle } from "../hooks/hooks.js";
import { formatDate, money, pluralize } from "../lib/format.js";

/** A clean one-page invoice. The Print button uses the browser's print dialog (Save as PDF works too). */
export default function Invoice() {
  const { id } = useParams();
  const inv = useGet(`/bookings/${id}/invoice`);
  useTitle(inv.data ? `Invoice ${inv.data.invoice.number}` : "Invoice");
  if (inv.error && !inv.data) return <EmptyState icon="search" title={inv.error} action={<Link className="btn" to="/bookings">Back to bookings</Link>}>Invoices are available once a job is completed.</EmptyState>;
  if (!inv.data) return <PageSkeleton />;
  const i = inv.data.invoice;
  return (
    <>
      <div className="row between no-print wrap invoice-bar">
        <Link to="/bookings" className="muted small">← Back to bookings</Link>
        <button className="btn btn-outline" onClick={() => window.print()}><Icon name="print" size={16} /> Print or save as PDF</button>
      </div>
      <article className="card invoice">
        <header className="row between top wrap">
          <div><p className="eyebrow">Tax invoice</p><h1>{i.number}</h1></div>
          <div className="right"><b>FixItNow</b><p className="muted small">Issued {formatDate(i.issuedOn)}</p></div>
        </header>
        <div className="inv-parties">
          <div><p className="label">Billed to</p><b>{i.customer}</b><p className="muted">{i.address}</p></div>
          <div><p className="label">Service by</p><b>{i.provider}</b><p className="muted">{i.service}{i.providerCity ? ` · ${i.providerCity}` : ""}</p></div>
          <div><p className="label">Job date</p><b>{formatDate(i.date)}</b><p className="muted">{i.timeLabel}</p></div>
        </div>
        <table className="inv-table">
          <thead><tr><th>Description</th><th className="num">Hours</th><th className="num">Rate</th><th className="num">Amount</th></tr></thead>
          <tbody><tr><td>{i.service} service</td><td className="num">{i.hours}</td><td className="num">{money(i.rateMinor)}</td><td className="num">{money(i.subtotalMinor)}</td></tr></tbody>
          <tfoot>
            <tr><td colSpan={3}>Subtotal ({pluralize(i.hours, "hour")})</td><td className="num">{money(i.subtotalMinor)}</td></tr>
            <tr><td colSpan={3}>GST @ {i.gstPercent}%</td><td className="num">{money(i.gstMinor)}</td></tr>
            <tr className="grand"><td colSpan={3}>Total</td><td className="num">{money(i.totalMinor)}</td></tr>
          </tfoot>
        </table>
        <p className="muted small">Payment is made directly to the provider. Thank you for using FixItNow.</p>
      </article>
    </>
  );
}
