import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import { useAction, useTitle } from "../hooks/hooks.js";
import { errorMessage } from "../lib/api.js";

export default function Register() {
  useTitle("Sign up");
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "customer", phone: "" });
  const [error, setError] = useState("");
  const [busy, run] = useAction();
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = (e) => {
    e.preventDefault(); setError("");
    run(async () => {
      try {
        const user = await register({ ...form, name: form.name.trim(), email: form.email.trim(), phone: form.phone.trim() || undefined });
        navigate(user.role === "provider" ? "/profile" : "/", { replace: true });
      } catch (err) { setError(errorMessage(err)); }
    });
  };
  return (
    <div className="auth-wrap">
      <form className="card stack auth-card" onSubmit={submit} noValidate>
        <h1>Create your account</h1>
        <div className="seg" role="radiogroup" aria-label="I want to">
          {[["provider", "Offer services"], ["customer", "Book services"]].map(([v, l]) => (
            <button key={v} type="button" role="radio" aria-checked={form.role === v} className={form.role === v ? "active" : ""} onClick={() => setForm({ ...form, role: v })}>{l}</button>
          ))}
        </div>
        <label>Full name<input autoComplete="name" required value={form.name} onChange={set("name")} /></label>
        <label>Email<input type="email" autoComplete="email" required value={form.email} onChange={set("email")} /></label>
        <label>Mobile number {form.role === "customer" && <span className="field-hint">(optional)</span>}
          <input type="tel" autoComplete="tel" placeholder="+91 98765 43210" required={form.role === "provider"} value={form.phone} onChange={set("phone")} />
          {form.role === "provider" && <span className="field-hint">Shared with customers only after you confirm a booking.</span>}
        </label>
        <label>Password<input type="password" autoComplete="new-password" minLength={8} required value={form.password} onChange={set("password")} /><span className="field-hint">At least 8 characters.</span></label>
        {error && <p className="alert error" role="alert">{error}</p>}
        <button className="btn btn-lg btn-block" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
        <p className="muted small center">Already registered? <Link to="/login">Log in</Link></p>
      </form>
    </div>
  );
}
