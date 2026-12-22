import Icon from "./Icon.jsx";

export function EmptyState({ icon = "search", title, children, action }) {
  return (
    <div className="card empty">
      <div className="empty-icon"><Icon name={icon} size={28} /></div>
      <h3>{title}</h3>
      {children && <p className="muted">{children}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="card empty" role="alert">
      <div className="empty-icon danger"><Icon name="close" size={26} /></div>
      <h3>Something went wrong</h3>
      <p className="muted">{message}</p>
      {onRetry && <button className="btn" onClick={onRetry}>Try again</button>}
    </div>
  );
}

import { STATUS_LABEL } from "../lib/format.js";
export const StatusBadge = ({ status }) => <span className={`badge status-${status}`}>{STATUS_LABEL[status] || status}</span>;
