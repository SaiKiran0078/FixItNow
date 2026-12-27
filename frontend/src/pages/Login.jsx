import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import { useAction, useTitle } from "../hooks/hooks.js";
import { errorMessage } from "../lib/api.js";
import PasswordInput from "../components/PasswordInput.jsx";

export default function Login() {
  useTitle("Log in");
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, run] = useAction();
  const from = location.state?.from;

  const submit = (e) => {
    e.preventDefault(); setError("");
    run(async () => {
      try { await login(form.email.trim(), form.password); navigate(from ? `${from.pathname}${from.search || ""}` : "/", { replace: true }); }
      catch (err) { setError(errorMessage(err)); }
    });
  };
  return (
    <div className="auth-wrap">
      <form className="card stack auth-card" onSubmit={submit} noValidate>
        <h1>Welcome back</h1>
        <p className="muted">Log in to manage your bookings.</p>
        {from && <p className="alert info">Please log in to continue.</p>}
        <label>Email<input id="email" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
        <PasswordInput label="Password" id="password" autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        {error && <p className="alert error" role="alert">{error}</p>}
        <button className="btn btn-lg btn-block" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
        <p className="muted small center">New here? <Link to="/register">Create an account</Link></p>
        {import.meta.env.DEV && <p className="muted tiny center">Demo: customer@demo.test or ravi@demo.test, password <code>password123</code></p>}
      </form>
    </div>
  );
}
