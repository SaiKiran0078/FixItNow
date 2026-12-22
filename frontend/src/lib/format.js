/** Formatting and date helpers. Money is always integer paise on the wire; dates are "YYYY-MM-DD" strings. */
export const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

/** 49900 -> "₹499", 117764 -> "₹1,177.64". Whole rupees drop the ".00". */
export function money(minor) {
  const rupees = (Number(minor) || 0) / 100;
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: Number.isInteger(rupees) ? 0 : 2, maximumFractionDigits: 2 }).format(rupees);
}

/** Rupees typed by a person ("499.5") -> paise, without floating point drift. Returns null for junk. */
export function toMinor(text) {
  const m = /^\s*(\d+)(?:\.(\d{1,2}))?\s*$/.exec(String(text));
  return m ? Number(m[1]) * 100 + Number((m[2] || "").padEnd(2, "0") || 0) : null;
}

/** addDays("2026-11-30", 1) -> "2026-12-01" (UTC arithmetic, no DST surprises). */
export function addDays(iso, days) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function formatDate(iso, opts = { weekday: "short", day: "numeric", month: "short", year: "numeric" }) {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-IN", { ...opts, timeZone: "UTC" });
}

/** The business "today" in a time zone, used only until /api/meta answers. */
export function todayIn(timeZone = "Asia/Kolkata", at = new Date()) {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(at);
}

export const hourLabel = (h) => `${String(h).padStart(2, "0")}:00`;

/** 9 -> "9 AM", 13 -> "1 PM", 24 -> "12 AM" */
export function friendlyHour(h) {
  const hh = h % 24;
  return `${hh % 12 === 0 ? 12 : hh % 12} ${hh >= 12 ? "PM" : "AM"}`;
}

export const timeRange = (start, hours = 1) => `${friendlyHour(start)} – ${friendlyHour(start + hours)}`;

export const initials = (name = "") => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";

export const pluralize = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** "2026-10-14T09:30:00" or "2026-10-14 09:30:00" -> a relative phrase such as "5 min ago". */
export function timeAgo(value, now = Date.now()) {
  if (!value) return "";
  const t = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${String(value).replace(" ", "T")}Z`);
  if (Number.isNaN(t)) return "";
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`;
  return new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

/** Popular starting points so the search works without sharing your location. */
export const CITIES = [
  { name: "New Delhi", lat: 28.6139, lng: 77.209 },
  { name: "Mumbai", lat: 19.076, lng: 72.8777 },
  { name: "Bengaluru", lat: 12.9716, lng: 77.5946 },
  { name: "Hyderabad", lat: 17.385, lng: 78.4867 },
  { name: "Chennai", lat: 13.0827, lng: 80.2707 },
  { name: "Kolkata", lat: 22.5726, lng: 88.3639 },
  { name: "Pune", lat: 18.5204, lng: 73.8567 },
];

export const STATUS_LABEL = { pending: "Awaiting reply", confirmed: "Confirmed", completed: "Completed", cancelled: "Cancelled", rejected: "Declined", expired: "Expired" };
