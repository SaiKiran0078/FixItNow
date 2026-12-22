import { useCallback, useEffect, useRef, useState } from "react";
import { api, isAbort, errorMessage, safeStorage } from "../lib/api.js";

/** Returns `value` after it stopped changing for `delay` ms (search-as-you-type). */
export function useDebounce(value, delay = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), delay); return () => clearTimeout(t); }, [value, delay]);
  return v;
}

/** Sets the browser tab title. */
export function useTitle(title) {
  useEffect(() => { document.title = title ? `${title} · FixItNow` : "FixItNow - Trusted home services near you"; }, [title]);
}

/**
 * GET a path and keep { data, error, loading, reload }. Late answers never overwrite newer ones (AbortController),
 * and `path = null` skips the request.
 */
export function useGet(path, params, deps = []) {
  const [state, setState] = useState({ data: null, error: "", loading: Boolean(path) });
  const [tick, setTick] = useState(0);
  const key = JSON.stringify(params || {});
  useEffect(() => {
    if (!path) { setState({ data: null, error: "", loading: false }); return undefined; }
    const ctrl = new AbortController();
    setState((s) => ({ ...s, error: "", loading: true }));
    api.get(path, params, ctrl.signal)
      .then((data) => setState({ data, error: "", loading: false }))
      .catch((e) => { if (!isAbort(e)) setState((s) => ({ data: s.data, error: errorMessage(e), loading: false })); });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, tick, ...deps]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload, setData: (data) => setState((s) => ({ ...s, data })) };
}

const THEME_KEY = "fixitnow_theme";
/** Manual light/dark switch that follows the OS until the person picks one. */
export function useTheme() {
  const [theme, setTheme] = useState(() => {
    const saved = safeStorage.get(THEME_KEY);
    const initial = saved === "light" || saved === "dark"
      ? saved
      : (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    // Apply before the first paint of the app shell so the page never flashes
    // into the opposite palette while the Navbar effect is waiting to run.
    if (typeof document !== "undefined") document.documentElement.setAttribute("data-theme", initial);
    return initial;
  });
  useEffect(() => { document.documentElement.setAttribute("data-theme", theme); }, [theme]);
  const toggle = useCallback(() => setTheme((t) => { const n = t === "dark" ? "light" : "dark"; safeStorage.set(THEME_KEY, n); return n; }), []);
  return { theme, toggle };
}

/** Runs an async action with a busy flag that cannot be triggered twice (double-click safe). */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const run = useCallback(async (fn) => {
    if (lock.current) return undefined;
    lock.current = true; setBusy(true);
    try { return await fn(); } finally { lock.current = false; setBusy(false); }
  }, []);
  return [busy, run];
}
