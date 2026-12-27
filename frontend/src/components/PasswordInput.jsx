import { useId, useState } from "react";

/** Password field with a show/hide switch. The switch sits outside the label so the field keeps a clean name. */
export default function PasswordInput({ label, hint, id, ...props }) {
  const [visible, setVisible] = useState(false);
  const autoId = useId();
  const inputId = id || autoId;
  return (
    <div className="password-field">
      <label htmlFor={inputId}>{label}</label>
      <div className="password-box">
        <input {...props} id={inputId} type={visible ? "text" : "password"} required />
        <button type="button" aria-pressed={visible} aria-controls={inputId} onClick={() => setVisible((v) => !v)}>{visible ? "Hide" : "Show"}</button>
      </div>
      {hint && <span className="field-hint">{hint}</span>}
    </div>
  );
}
