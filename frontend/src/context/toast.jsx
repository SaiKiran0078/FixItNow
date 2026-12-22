import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";

const ToastContext = createContext(null);

/** Small auto-dismissing notices: const toast = useToast(); toast.success("Saved"). */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const next = useRef(1);
  const dismiss = useCallback((id) => setToasts((l) => l.filter((t) => t.id !== id)), []);
  const push = useCallback((type, message) => {
    const id = next.current++;
    setToasts((l) => [...l.slice(-3), { id, type, message }]);
    setTimeout(() => dismiss(id), type === "error" ? 6500 : 4000);
  }, [dismiss]);
  const api = useMemo(() => ({ success: (m) => push("success", m), error: (m) => push("error", m), info: (m) => push("info", m) }), [push]);
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="toasts no-print" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            <span aria-hidden="true" className="toast-icon">{t.type === "success" ? "✓" : t.type === "error" ? "!" : "i"}</span>
            <span className="grow">{t.message}</span>
            <button className="icon-btn" aria-label="Dismiss notification" onClick={() => dismiss(t.id)}>✕</button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
export const useToast = () => useContext(ToastContext);
