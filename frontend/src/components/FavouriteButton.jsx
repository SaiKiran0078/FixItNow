import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, errorMessage } from "../lib/api.js";
import { useAuth } from "../context/auth.jsx";
import { useToast } from "../context/toast.jsx";
import Icon from "./Icon.jsx";

/** Heart toggle. Optimistic, rolls back on failure. Hidden for providers (only customers save favourites). */
export default function FavouriteButton({ providerId, initial, onChange, label }) {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [on, setOn] = useState(Boolean(initial));
  const [busy, setBusy] = useState(false);
  if (user?.role === "provider") return null;

  async function toggle(e) {
    e.preventDefault(); e.stopPropagation(); // the card around it is a link
    if (!user) { navigate("/login", { state: { from: location } }); return; }
    if (busy) return;
    const next = !on;
    setOn(next); setBusy(true);
    try {
      await (next ? api.put(`/favourites/${providerId}`) : api.del(`/favourites/${providerId}`));
      onChange?.(next);
    } catch (err) { setOn(!next); toast.error(errorMessage(err)); } finally { setBusy(false); }
  }
  return (
    <button type="button" className={`fav ${on ? "on" : ""} ${label ? "with-label" : ""}`} aria-pressed={on} aria-label={on ? "Remove from favourites" : "Save to favourites"} onClick={toggle}>
      <Icon name="heart" size={18} />{label && <span>{on ? "Saved" : "Save"}</span>}
    </button>
  );
}
