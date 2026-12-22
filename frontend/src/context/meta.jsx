import { createContext, useContext, useEffect, useState } from "react";
import { api } from "../lib/api.js";
import { todayIn } from "../lib/format.js";

/** Booking rules and the business "today" come from the server so the client can never disagree with it. */
const FALLBACK = { timezone: "Asia/Kolkata", maxAdvanceDays: 60, maxDurationHours: 8, gstPercent: 18, cancelCutoffHours: 2, paymentsEnabled: false, today: null };
const MetaContext = createContext({ ...FALLBACK, today: todayIn() });

export function MetaProvider({ children }) {
  const [meta, setMeta] = useState({ ...FALLBACK, today: todayIn() });
  useEffect(() => { api.get("/meta").then((m) => setMeta(m)).catch(() => {}); }, []);
  return <MetaContext.Provider value={meta}>{children}</MetaContext.Provider>;
}
export const useMeta = () => useContext(MetaContext);
