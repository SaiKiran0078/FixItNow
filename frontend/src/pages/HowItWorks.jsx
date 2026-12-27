import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import Icon from "../components/Icon.jsx";
import { useTitle } from "../hooks/hooks.js";
import { FAQS, HOW_STEPS } from "../lib/howItWorks.js";

export default function HowItWorks() {
  useTitle("How it works");
  const { user } = useAuth();
  const [audience, setAudience] = useState(user?.role === "provider" ? "provider" : "customer");
  return (
    <div className="guide">
      <header className="offer-hero">
        <p className="eyebrow">A CLEARER WAY TO BOOK</p>
        <h1>How FixItNow <span>works</span></h1>
        <p>Pick who you are and follow four simple steps.</p>
        <div className="audience-switch" role="group" aria-label="Show steps for">
          {[["customer", "I need a service"], ["provider", "I offer a service"]].map(([value, label]) => <button key={value} type="button" aria-pressed={audience === value} onClick={() => setAudience(value)}>{label}</button>)}
        </div>
      </header>
      <ol className="guide-timeline">
        {HOW_STEPS[audience].map(({ title, text, tip, icon }, index) => (
          <li key={title} className="card">
            <span className="guide-marker"><Icon name={icon} size={20} /></span>
            <div>
              <p className="eyebrow">STEP {index + 1}</p>
              <h2>{title}</h2>
              <p className="muted">{text}</p>
              <p className="how-step-tip"><Icon name="check" size={14} />{tip}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="how-actions center-row">
        {audience === "customer"
          ? <Link className="btn btn-accent btn-lg" to="/#services">Find a professional <Icon name="arrow-right" size={16} /></Link>
          : <Link className="btn btn-accent btn-lg" to="/offer-service">List your service <Icon name="arrow-right" size={16} /></Link>}
      </div>
      <section className="guide-faq" aria-labelledby="faq-heading">
        <h2 id="faq-heading">Common questions</h2>
        {FAQS.map(([question, answer]) => <details key={question} className="card"><summary>{question}<Icon name="chevron-down" size={18} /></summary><p className="muted">{answer}</p></details>)}
      </section>
    </div>
  );
}
