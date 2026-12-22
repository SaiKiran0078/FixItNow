import { useEffect, useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useToast } from "../context/toast.jsx";
import { useMeta } from "../context/meta.jsx";
import Icon from "./Icon.jsx";

let sdkPromise;
function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve(true);
  if (sdkPromise) return sdkPromise;
  sdkPromise = new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    script.onload = () => resolve(Boolean(window.Razorpay));
    script.onerror = () => resolve(false);
    document.head.appendChild(script);
  });
  return sdkPromise;
}

export default function PaymentButton({ booking }) {
  const toast = useToast();
  const { paymentsEnabled } = useMeta();
  const [busy, setBusy] = useState(false);
  const [payment, setPayment] = useState(null);
  useEffect(() => {
    let active = true;
    api.get(`/bookings/${booking.id}/payments`).then((result) => {
      if (active) setPayment(result.payments?.[0] || null);
    }).catch(() => {});
    return () => { active = false; };
  }, [booking.id]);
  useEffect(() => {
    if (payment?.status !== "authorized") return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== "visible") return;
      api.get(`/bookings/${booking.id}/payments`).then((result) => setPayment(result.payments?.[0] || null)).catch(() => {});
    }, 8000);
    return () => window.clearInterval(timer);
  }, [booking.id, payment?.status]);

  async function pay() {
    if (busy) return;
    setBusy(true);
    try {
      const sdkReady = await loadRazorpay();
      if (!sdkReady) throw new Error("The secure payment window could not load. Check your connection and try again.");
      const order = await api.post(`/bookings/${booking.id}/payments/razorpay/order`);
      const checkout = new window.Razorpay({
        key: order.keyId,
        amount: order.amount,
        currency: order.currency,
        name: "FixItNow",
        description: `Booking #${booking.id}`,
        order_id: order.orderId,
        prefill: {},
        notes: { bookingId: String(booking.id) },
        theme: { color: "#6558e8" },
        handler: async (response) => {
          try {
            const verified = await api.post("/payments/razorpay/verify", { orderId: response.razorpay_order_id, paymentId: response.razorpay_payment_id, signature: response.razorpay_signature });
            setPayment({ status: verified.status, amountMinor: order.amount, currency: order.currency });
            toast.success("Payment signature verified. Final payment confirmation will arrive from the gateway.");
          } catch (e) { toast.error(errorMessage(e)); }
          finally { setBusy(false); }
        },
        modal: { ondismiss: () => setBusy(false) },
      });
      checkout.on("payment.failed", (response) => { toast.error(response?.error?.description || "Payment was not completed."); setBusy(false); });
      checkout.open();
    } catch (e) { toast.error(errorMessage(e)); setBusy(false); }
  }

  if (!paymentsEnabled && !payment) return <span className="small muted" title="Online checkout has not been configured by the marketplace administrator">Online payments unavailable</span>;
  if (payment?.status === "captured") return <span className="badge status-completed"><Icon name="check-circle" size={13}/> Paid</span>;
  if (payment?.status === "authorized") return <span className="badge status-confirmed">Payment authorized · awaiting settlement</span>;
  return <button className="btn btn-outline btn-sm" onClick={pay} disabled={busy}><Icon name="credit-card" size={14}/>{busy ? "Opening secure checkout…" : "Pay securely"}</button>;
}
