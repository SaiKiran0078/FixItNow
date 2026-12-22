import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useMeta } from "../context/meta.jsx";
import { useToast } from "../context/toast.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import Stars from "../components/Stars.jsx";
import Icon from "../components/Icon.jsx";
import PaymentButton from "../components/PaymentButton.jsx";
import { ProviderCardSkeleton } from "../components/Skeleton.jsx";
import { EmptyState, ErrorState, StatusBadge } from "../components/States.jsx";
import { useAction, useGet, useTitle } from "../hooks/hooks.js";
import { formatDate, money, pluralize, timeRange, toMinor } from "../lib/format.js";

const TABS = [["upcoming", "Upcoming"], ["past", "Past"], ["", "All"]];

export default function Bookings() {
  const { user } = useAuth();
  const isPro = user.role === "provider";
  useTitle(isPro ? "Jobs" : "My bookings");
  const [tab, setTab] = useState("upcoming");
  const list = useGet("/bookings", { status: tab });
  const [dialog, setDialog] = useState(null); // { kind, booking }
  const [busy, run] = useAction();
  const [hours, setHours] = useState(1);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [reply, setReply] = useState("");
  const [disputeReason, setDisputeReason] = useState("service_quality");
  const [disputeDescription, setDisputeDescription] = useState("");
  const [refundAmount, setRefundAmount] = useState("");
  const [refundReason, setRefundReason] = useState("");
  const toast = useToast();
  const meta = useMeta();
  const bookings = list.data?.bookings || [];

  const open = (kind, booking) => {
    setDialog({ kind, booking }); setHours(booking.durationHours); setRating(5); setComment(""); setReply("");
    setDisputeReason("service_quality"); setDisputeDescription("");
    setRefundAmount(((booking.estimatedMinor || booking.rateMinor * booking.durationHours || 0) / 100).toFixed(2)); setRefundReason("");
  };
  const close = () => setDialog(null);

  function submit(extra) {
    const { kind, booking } = dialog;
    run(async () => {
      try {
        if (kind === "review") { await api.post(`/bookings/${booking.id}/review`, { rating, comment: comment.trim() || undefined }); toast.success("Thanks for your review!"); }
        else if (kind === "reply") { await api.post(`/bookings/${booking.id}/review/reply`, { reply: reply.trim() }); toast.success("Reply posted."); }
        else if (kind === "dispute") {
          await api.post(`/bookings/${booking.id}/disputes`, { reason: disputeReason, description: disputeDescription.trim() });
          toast.success("Support case opened. You can follow its progress in Support cases.");
        }
        else if (kind === "refund") {
          const amountMinor = toMinor(refundAmount);
          if (!Number.isSafeInteger(amountMinor) || amountMinor < 100) throw new Error("Enter a refund amount of at least ₹1.00.");
          await api.post(`/bookings/${booking.id}/refunds`, { amountMinor, reason: refundReason.trim() });
          toast.success("Refund request submitted for operations review.");
        }
        else {
          const body = { action: kind };
          if (kind === "complete") body.hoursWorked = hours;
          if (kind === "cancel" && extra) body.reason = extra;
          await api.patch(`/bookings/${booking.id}/status`, body);
          toast.success({ confirm: "Booking confirmed.", reject: "Request declined.", complete: "Job marked completed. The invoice is ready.", cancel: "Booking cancelled." }[kind]);
        }
        close();
      } catch (e) { toast.error(errorMessage(e)); close(); }
      list.reload();
    });
  }

  const quick = (kind, b) => run(async () => {
    try { await api.patch(`/bookings/${b.id}/status`, { action: kind }); toast.success(kind === "confirm" ? "Booking confirmed." : "Request declined."); }
    catch (e) { toast.error(errorMessage(e)); }
    list.reload();
  });

  return (
    <>
      <div className="page-head">
        <div><h1>{isPro ? "Jobs" : "My bookings"}</h1><p className="muted">{isPro ? "Requests from customers, and the work you have lined up." : "Everything you have booked, in one place."}</p></div>
        <div className="seg" role="tablist" aria-label="Filter bookings">
          {TABS.map(([v, l]) => <button key={l} role="tab" aria-selected={tab === v} className={tab === v ? "active" : ""} onClick={() => setTab(v)}>{l}</button>)}
        </div>
      </div>

      {list.loading && !list.data && [0, 1, 2].map((i) => <ProviderCardSkeleton key={i} />)}
      {list.error && !list.data && <ErrorState message={list.error} onRetry={list.reload} />}
      {!isPro && <div className="row between wrap booking-support-links"><Link className="btn btn-outline btn-sm" to="/disputes"><Icon name="life-buoy" size={14}/> My support cases</Link></div>}

      {list.data && bookings.length === 0 && (
        <EmptyState icon="calendar" title={tab === "upcoming" ? "Nothing coming up" : "Nothing here yet"} action={!isPro && <Link to="/" className="btn">Find a pro</Link>}>
          {isPro ? "New requests will appear here, and you will get a notification." : "Book a pro and it will show up here."}
        </EmptyState>
      )}

      <ul className="plain stack">
        {bookings.map((b) => (
          <li key={b.id} className="card booking">
            <div className="row between wrap top">
              <div>
                <h3>{b.categoryIcon} {isPro ? b.customerName : b.providerName} <span className="muted small">· {b.category}</span></h3>
                <p className="row tight wrap"><Icon name="calendar" size={15} /> {formatDate(b.date)} · {timeRange(b.startHour, b.durationHours)} <span className="muted">({pluralize(b.durationHours, "hr")})</span></p>
              </div>
              <StatusBadge status={b.status} />
            </div>
            <p className="muted small"><Icon name="pin" size={13} /> {b.address}</p>
            {b.notes && <p className="note-text">“{b.notes}”</p>}
            <p className="small muted">{b.status === "completed" ? `Billed ${money(b.estimatedMinor)} incl. GST for ${pluralize(b.hoursWorked, "hour")}` : `${money(b.rateMinor)}/hr · about ${money(b.estimatedMinor)} incl. ${meta.gstPercent}% GST`}</p>
            {b.contactPhone && <p className="row tight"><Icon name="phone" size={15} /> <a href={`tel:${b.contactPhone}`}>{b.contactPhone}</a></p>}
            {b.status === "cancelled" && <p className="small muted">Cancelled by the {b.cancelledBy}{b.cancelReason ? `: “${b.cancelReason}”` : ""}</p>}
            {b.status === "pending" && !isPro && <p className="small muted">Waiting for {b.providerName.split(" ")[0]} to confirm. You can cancel any time.</p>}
            {b.status === "confirmed" && !b.canCancel && !isPro && b.date >= meta.today && <p className="small muted">Free cancellation has ended ({meta.cancelCutoffHours} h before start). Please call the provider.</p>}
            {b.reviewed && (
              <div className="review-box">
                <div className="row tight"><Stars value={b.reviewRating} /> <span className="small muted">{isPro ? "Customer review" : "Your review"}</span></div>
                {b.reviewComment && <p className="small">{b.reviewComment}</p>}
                {b.reviewReply && <p className="small reply"><b>{isPro ? "Your reply" : "Reply"}:</b> {b.reviewReply}</p>}
              </div>
            )}

            <div className="row wrap actions">
              {isPro && b.status === "pending" && <><button className="btn btn-sm" disabled={busy} onClick={() => quick("confirm", b)}>Confirm</button><button className="btn btn-outline btn-sm" disabled={busy} onClick={() => quick("reject", b)}>Decline</button></>}
              {isPro && b.status === "confirmed" && (
                <button className="btn btn-sm" disabled={!b.canComplete} title={b.canComplete ? "" : "Available once the job has started"} onClick={() => open("complete", b)}>Mark completed</button>
              )}
              {b.canCancel && <button className="btn btn-ghost btn-sm danger-text" onClick={() => open("cancel", b)}>Cancel</button>}
              {b.status === "confirmed" || b.status === "completed" ? <Link className="btn btn-outline btn-sm" to={`/bookings/${b.id}/track`}><Icon name="route" size={14}/> Track job</Link> : null}
              {(b.status === "confirmed" || b.status === "completed") && <Link className="btn btn-outline btn-sm" to={`/messages?bookingId=${b.id}`}><Icon name="message-circle" size={14}/> Message</Link>}
              {!isPro && (b.status === "confirmed" || b.status === "completed") && <PaymentButton booking={b} />}
              {!isPro && b.disputeId && <Link className="btn btn-outline btn-sm" to="/disputes"><Icon name="life-buoy" size={14}/> Support case #{b.disputeId}</Link>}
              {!isPro && !b.disputeId && (b.status === "confirmed" || b.status === "completed") && <button className="btn btn-ghost btn-sm" onClick={() => open("dispute", b)}><Icon name="life-buoy" size={14}/> Raise issue</button>}
              {!isPro && b.hasCapturedPayment && ["cancelled", "completed"].includes(b.status) && <><button className="btn btn-ghost btn-sm" onClick={() => open("refund", b)}><Icon name="undo-2" size={14}/> Request refund</button><Link className="btn btn-ghost btn-sm" to={`/bookings/${b.id}/refunds`}>Refund history</Link></>}
              {b.status === "completed" && <Link className="btn btn-outline btn-sm" to={`/bookings/${b.id}/invoice`}>View invoice</Link>}
              {!isPro && b.status === "completed" && !b.reviewed && <button className="btn btn-sm" onClick={() => open("review", b)}>Leave a review</button>}
              {isPro && b.reviewed && !b.reviewReply && <button className="btn btn-outline btn-sm" onClick={() => open("reply", b)}>Reply to review</button>}
              {!isPro && <Link className="btn btn-ghost btn-sm" to={`/providers/${b.providerId}`}>{b.status === "completed" ? "Book again" : "View profile"}</Link>}
            </div>
          </li>
        ))}
      </ul>

      <ConfirmDialog open={dialog?.kind === "dispute"} title="Open a support case" message="Tell our operations team what happened. Your professional will be notified that a case was opened." confirmLabel="Submit support case" cancelLabel="Not now" busy={busy || disputeDescription.trim().length < 8} onCancel={close} onConfirm={() => submit()}>
        <label>Reason<select value={disputeReason} onChange={(e) => setDisputeReason(e.target.value)}><option value="service_quality">Service quality</option><option value="damage">Property damage</option><option value="no_show">Professional did not arrive</option><option value="billing">Billing issue</option><option value="safety">Safety concern</option><option value="professional_conduct">Professional conduct</option><option value="other">Other</option></select></label>
        <label>What happened?<textarea rows={4} minLength={8} maxLength={2000} value={disputeDescription} onChange={(e) => setDisputeDescription(e.target.value)} placeholder="Describe the issue and what outcome would help." /></label>
      </ConfirmDialog>
      <ConfirmDialog open={dialog?.kind === "refund"} title="Request a refund" message="Refund requests are reviewed by FixItNow operations. A request is not a confirmation that money has been returned." confirmLabel="Submit refund request" cancelLabel="Not now" busy={busy || refundReason.trim().length < 8 || Number(refundAmount) <= 0} onCancel={close} onConfirm={() => submit()}>
        <label>Amount (INR)<input inputMode="decimal" type="number" min="1" step="0.01" value={refundAmount} onChange={(e) => setRefundAmount(e.target.value)} /></label>
        <label>Reason<textarea rows={3} minLength={8} maxLength={500} value={refundReason} onChange={(e) => setRefundReason(e.target.value)} placeholder="Explain why you are requesting a refund." /></label>
        <p className="muted tiny">The final refundable balance is checked by the server against captured payments and previous refund requests.</p>
      </ConfirmDialog>
      <ConfirmDialog open={dialog?.kind === "cancel"} title="Cancel this booking?" message={dialog ? `${formatDate(dialog.booking.date)} · ${timeRange(dialog.booking.startHour, dialog.booking.durationHours)}. The slot becomes free for others.` : ""}
        confirmLabel="Cancel booking" danger askReason reasonLabel="Tell them why (optional)" busy={busy} onCancel={close} onConfirm={submit} />
      <ConfirmDialog open={dialog?.kind === "complete"} title="Mark the job completed" message="How many hours did you work? The invoice is based on this." confirmLabel="Complete job" cancelLabel="Not yet" busy={busy} onCancel={close} onConfirm={() => submit()}>
        <label>Hours worked<select value={hours} onChange={(e) => setHours(Number(e.target.value))}>{Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{pluralize(n, "hour")}</option>)}</select></label>
        {dialog?.kind === "complete" && <p className="small muted">Invoice subtotal: {money(dialog.booking.rateMinor * hours)} plus {meta.gstPercent}% GST.</p>}
      </ConfirmDialog>
      <ConfirmDialog open={dialog?.kind === "review"} title="How did it go?" confirmLabel="Post review" cancelLabel="Later" busy={busy} onCancel={close} onConfirm={() => submit()}>
        <Stars value={rating} onChange={setRating} />
        <label>Comment <span className="field-hint">(optional)</span><textarea rows={3} maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder="What went well?" /></label>
      </ConfirmDialog>
      <ConfirmDialog open={dialog?.kind === "reply"} title="Reply to this review" confirmLabel="Post reply" cancelLabel="Not now" busy={busy || reply.trim().length < 2} onCancel={close} onConfirm={() => submit()}>
        <label>Your reply<textarea rows={3} maxLength={500} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Thank the customer, keep it friendly." /></label>
      </ConfirmDialog>
    </>
  );
}
