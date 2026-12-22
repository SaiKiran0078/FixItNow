import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { AUTH_EXPIRED_EVENT, api, tokenStore } from "../lib/api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(tokenStore.get()));

  useEffect(() => {
    if (!tokenStore.get()) return;
    api.get("/auth/me")
      .then((r) => setUser(r.user))
      .catch((e) => { if (e.status === 401) tokenStore.clear(); }) // a flaky network must not log anyone out
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const onExpired = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, []);

  const authenticate = useCallback(async (path, payload) => {
    const res = await api.post(`/auth/${path}`, payload);
    tokenStore.set(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const value = useMemo(() => ({
    user, loading,
    login: (email, password) => authenticate("login", { email, password }),
    register: (payload) => authenticate("register", payload),
    setUser,
    /** After a password change the server issues a fresh token (the old one stops working). */
    adopt: (token, u) => { tokenStore.set(token); setUser(u); },
    logout: () => { tokenStore.clear(); setUser(null); },
  }), [user, loading, authenticate]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
export const useAuth = () => useContext(AuthContext);
