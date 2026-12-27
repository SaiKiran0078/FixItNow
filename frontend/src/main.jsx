import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "leaflet/dist/leaflet.css";
import "@fontsource-variable/sora";
import "@fontsource-variable/manrope";
import "./styles.css";
import "./theme.css";
import App from "./App.jsx";
import { AuthProvider } from "./context/auth.jsx";
import { MetaProvider } from "./context/meta.jsx";
import { ToastProvider } from "./context/toast.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <MetaProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </MetaProvider>
      </ToastProvider>
    </BrowserRouter>
  </React.StrictMode>
);

// After a new deployment, an open tab may ask for a page chunk that no longer exists: reload once to get the new build.
window.addEventListener("vite:preloadError", (event) => {
  try {
    if (Date.now() - Number(sessionStorage.getItem("fixitnow_reloaded") || 0) < 30000) return;
    sessionStorage.setItem("fixitnow_reloaded", String(Date.now()));
  } catch { return; }
  event.preventDefault();
  window.location.reload();
});

if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}), { once: true });
}
