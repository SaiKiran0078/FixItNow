import { useId } from "react";
import Icon from "./Icon.jsx";

/** Read-only star row (supports halves) or, with onChange, an accessible radio group for picking a rating. */
export default function Stars({ value = 0, onChange, size = 15 }) {
  const uid = useId().replace(/:/g, "");
  if (onChange) {
    return (
      <div className="stars pick" role="radiogroup" aria-label="Rating">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={`${n} star${n > 1 ? "s" : ""}`}
            className={n <= value ? "on" : ""} onClick={() => onChange(n)}><Icon name="star" size={size + 9} /></button>
        ))}
      </div>
    );
  }
  return (
    <span className="stars" role="img" aria-label={`${value} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => {
        const fill = Math.round(Math.max(0, Math.min(1, value - (n - 1))) * 100);
        const gid = `${uid}-${n}`;
        return (
          <svg key={n} width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <defs><linearGradient id={gid}><stop offset={`${fill}%`} stopColor="var(--accent)" /><stop offset={`${fill}%`} stopColor="var(--border-strong)" /></linearGradient></defs>
            <path fill={`url(#${gid})`} d="m12 2.5 2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9z" />
          </svg>
        );
      })}
    </span>
  );
}
