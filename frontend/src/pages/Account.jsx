import { useState } from "react";
import { api, errorMessage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useToast } from "../context/toast.jsx";
import Avatar from "../components/Avatar.jsx";
import { useAction, useTitle } from "../hooks/hooks.js";

export default function Account() {
  useTitle("Account");
  const { user, setUser, adopt } = useAuth();
  const toast = useToast();
  const [profile, setProfile] = useState({ name: user.name, phone: user.phone || "" });
  const [pw, setPw] = useState({ currentPassword: "", newPassword: "" });
  const [profileError, setProfileError] = useState("");
  const [pwError, setPwError] = useState("");
  const [busyP, runP] = useAction();
  const [busyW, runW] = useAction();

  const saveProfile = (e) => { e.preventDefault(); setProfileError(""); runP(async () => {
    try {
      const body = { name: profile.name.trim() };
      if (profile.phone.trim() || user.role === "customer") body.phone = profile.phone.trim() || null;
      const r = await api.patch("/auth/me", body);
      setUser(r.user); toast.success("Profile saved.");
    } catch (err) { setProfileError(errorMessage(err)); }
  }); };
  const savePassword = (e) => { e.preventDefault(); setPwError(""); runW(async () => {
    try {
      const r = await api.post("/auth/change-password", pw);
      adopt(r.token, r.user); setPw({ currentPassword: "", newPassword: "" }); toast.success("Password changed. Other devices were signed out.");
    } catch (err) { setPwError(errorMessage(err)); }
  }); };

  return (
    <div className="stack narrow">
      <div className="card row"><Avatar name={user.name} size="lg" /><div><h1>{user.name}</h1><p className="muted">{user.email} · <span className="cap">{user.role}</span></p></div></div>
      <form className="card stack" onSubmit={saveProfile} noValidate>
        <h2>Your details</h2>
        <label>Full name<input required value={profile.name} onChange={(e) => setProfile({ ...profile, name: e.target.value })} /></label>
        <label>Mobile number {user.role === "customer" && <span className="field-hint">(optional)</span>}<input type="tel" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} placeholder="+91 98765 43210" />
          <span className="field-hint">{user.role === "provider" ? "Shared with a customer only after you confirm their booking." : "Shared with a provider only after they confirm your booking."}</span></label>
        {profileError && <p className="alert error" role="alert">{profileError}</p>}
        <button className="btn self-start" disabled={busyP}>{busyP ? "Saving…" : "Save changes"}</button>
      </form>
      <form className="card stack" onSubmit={savePassword} noValidate>
        <h2>Change password</h2>
        <label>Current password<input type="password" autoComplete="current-password" required value={pw.currentPassword} onChange={(e) => setPw({ ...pw, currentPassword: e.target.value })} /></label>
        <label>New password<input type="password" autoComplete="new-password" minLength={8} required value={pw.newPassword} onChange={(e) => setPw({ ...pw, newPassword: e.target.value })} /><span className="field-hint">At least 8 characters. Changing it signs out your other devices.</span></label>
        {pwError && <p className="alert error" role="alert">{pwError}</p>}
        <button className="btn self-start" disabled={busyW}>{busyW ? "Updating…" : "Update password"}</button>
      </form>
    </div>
  );
}
