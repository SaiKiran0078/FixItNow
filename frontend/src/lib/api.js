/** One small fetch wrapper: bearer token, JSON in/out, cancellable, and errors that carry the server's friendly message. */
const TOKEN_KEY = "fixitnow_token";
const BASE = import.meta.env?.VITE_API_URL || "/api";
export const AUTH_EXPIRED_EVENT = "fixitnow:auth-expired";

export const safeStorage = {
  get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode: it just will not persist */ } },
  remove: (k) => { try { localStorage.removeItem(k); } catch { /* ignore */ } },
};
export const tokenStore = { get: () => safeStorage.get(TOKEN_KEY), set: (t) => safeStorage.set(TOKEN_KEY, t), clear: () => safeStorage.remove(TOKEN_KEY) };

export class ApiError extends Error {
  constructor(message, { status = 0, code = "ERROR", details } = {}) {
    super(message);
    this.status = status; this.code = code; this.details = details;
  }
}
export const isAbort = (e) => e?.name === "AbortError";

function query(params) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params || {})) if (v !== undefined && v !== null && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}

export async function request(path, { method = "GET", body, params, signal, headers: extraHeaders = {} } = {}) {
  const headers = { Accept: "application/json", ...extraHeaders };
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(`${BASE}${path}${query(params)}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal });
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError("Can't reach the server. Check your connection and try again.");
  }
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* empty or non-JSON body */ }
  if (!res.ok) {
    const err = data?.error || {};
    // An expired token on a protected call: clear it and tell the app (no hard reload).
    if (res.status === 401 && token && !path.startsWith("/auth/login") && !path.startsWith("/auth/register")) {
      tokenStore.clear();
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    }
    throw new ApiError(err.message || `Something went wrong (${res.status})`, { status: res.status, code: err.code, details: err.details });
  }
  return data;
}

export const api = {
  get: (path, params, signal) => request(path, { params, signal }),
  post: (path, body = {}) => request(path, { method: "POST", body }),
  put: (path, body = {}) => request(path, { method: "PUT", body }),
  patch: (path, body = {}) => request(path, { method: "PATCH", body }),
  del: (path) => request(path, { method: "DELETE" }),
  request,
};

export const errorMessage = (e) => (e instanceof Error ? e.message : "Something went wrong");
