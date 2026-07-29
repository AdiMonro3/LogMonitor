// Small reusable presentational bits shared across pages.

export function Page({ title, subtitle, actions, children }) {
  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>{title}</h1>
          {subtitle && <p className="subtitle">{subtitle}</p>}
        </div>
        {actions && <div className="page-actions">{actions}</div>}
      </header>
      {children}
    </div>
  );
}

// Colour-coded pill for log levels, anomaly severities and alert statuses.
export function Badge({ kind = "level", value }) {
  const cls = `badge ${kind}-${String(value).toLowerCase()}`;
  return <span className={cls}>{value}</span>;
}

export function Empty({ children }) {
  return <div className="empty">{children}</div>;
}

export function ErrorNote({ error }) {
  if (!error) return null;
  return <div className="error-note">{error.detail || error.message}</div>;
}

export function Spinner() {
  return <div className="spinner" aria-label="Loading" />;
}

// Shimmering placeholder block — used while data loads.
export function Skeleton({ w = "100%", h = 16, style }) {
  return <span className="skeleton" style={{ width: w, height: h, ...style }} />;
}

// A table-shaped skeleton for list pages.
export function TableSkeleton({ rows = 6, cols = 4 }) {
  return (
    <div className="skeleton-table" aria-label="Loading">
      {Array.from({ length: rows }).map((_, r) => (
        <div className="skeleton-row" key={r}>
          {Array.from({ length: cols }).map((_, c) => (
            <Skeleton key={c} h={14} w={c === cols - 1 ? "60%" : "80%"} />
          ))}
        </div>
      ))}
    </div>
  );
}

export function StatCard({ label, value, hint, tone = "default" }) {
  return (
    <div className={`stat-card tone-${tone}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

export function fmtTime(ts) {
  if (!ts) return "—";
  const d = new Date(ts);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}
