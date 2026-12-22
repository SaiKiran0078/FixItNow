import { useEffect, useRef, useState } from "react";

/** Modal confirmation: focus moves in, Tab stays inside, Escape cancels, focus returns to the trigger. */
export default function ConfirmDialog({ open, title, message, confirmLabel = "Confirm", cancelLabel = "Keep it", danger, busy, askReason, reasonLabel = "Reason (optional)", onConfirm, onCancel, children }) {
  const box = useRef(null);
  const [reason, setReason] = useState("");
  useEffect(() => {
    if (!open) return undefined;
    setReason("");
    const previous = document.activeElement;
    box.current?.querySelector("textarea, button")?.focus();
    const onKey = (e) => {
      if (e.key === "Escape") onCancel();
      if (e.key !== "Tab") return;
      const items = [...box.current.querySelectorAll("button:not([disabled]), textarea, input, select")];
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); previous?.focus?.(); };
  }, [open, onCancel]);
  if (!open) return null;
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onCancel()}>
      <div className="modal card" role="dialog" aria-modal="true" aria-labelledby="dlg-title" ref={box}>
        <h3 id="dlg-title">{title}</h3>
        {message && <p className="muted">{message}</p>}
        {askReason && (
          <label>{reasonLabel}
            <textarea maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} rows={3} />
          </label>
        )}
        {children}
        <div className="row end">
          <button className="btn btn-ghost" onClick={onCancel} disabled={busy}>{cancelLabel}</button>
          <button className={`btn ${danger ? "btn-danger" : ""}`} onClick={() => onConfirm(reason.trim() || undefined)} disabled={busy}>{busy ? "Working…" : confirmLabel}</button>
        </div>
      </div>
    </div>
  );
}
