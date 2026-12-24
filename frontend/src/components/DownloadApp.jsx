import { useEffect, useState } from "react";
import Icon from "./Icon.jsx";

export default function DownloadApp() {
  const [promptEvent, setPromptEvent] = useState(null);
  const [installed, setInstalled] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    setInstalled(Boolean(
      window.matchMedia?.("(display-mode: standalone)").matches || navigator.standalone === true,
    ));
    const onPrompt = (event) => {
      event.preventDefault();
      setPromptEvent(event);
    };
    const onInstalled = () => {
      setInstalled(true);
      setPromptEvent(null);
    };
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  async function install() {
    if (!promptEvent) {
      setMessage("Open your browser menu and choose Install app or Add to Home Screen.");
      return;
    }
    const event = promptEvent;
    setPromptEvent(null);
    try {
      await event.prompt();
      const choice = await event.userChoice;
      if (choice?.outcome === "accepted") setInstalled(true);
    } catch {
      // Installation remains optional; the website continues to work normally.
    }
  }

  return (
    <section className="home-install-wrap container-inner no-print" aria-label="Install FixItNow">
      <div className="home-install-mark"><Icon name="smartphone" size={23} /></div>
      <div className="home-install-copy"><span className="home-install-eyebrow">FIXITNOW, WHEREVER YOU NEED IT</span><strong>Home help, one tap away.</strong><p>Your home services, ready whenever you need a hand.</p></div>
      <div className="home-install-action">
        {installed ? (
          <span className="home-install-status" role="status"><Icon name="check-circle" size={16} /> App installed</span>
        ) : (
          <button type="button" className="btn btn-accent btn-sm" onClick={install}>
            <Icon name="download" size={15} /> Install App <Icon name="arrow-right" size={14} />
          </button>
        )}
        {message && <span className="home-install-message" role="status">{message}</span>}
      </div>
    </section>
  );
}
