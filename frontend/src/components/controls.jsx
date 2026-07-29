// Reusable toolbar controls: time-range selector, pagination, auto-refresh toggle.

import { RANGES } from "../lib/time.js";

export function TimeRangePicker({ value, onChange }) {
  return (
    <div className="segmented" role="group" aria-label="Time range">
      {RANGES.map((r) => (
        <button
          key={r.key}
          className={"segment" + (value === r.key ? " active" : "")}
          onClick={() => onChange(r.key)}
        >
          {r.label.replace("Last ", "")}
        </button>
      ))}
    </div>
  );
}

export function Pagination({ page, hasPrev, hasNext, onPrev, onNext }) {
  if (!hasPrev && !hasNext) return null;
  return (
    <div className="pagination">
      <button className="btn ghost small" onClick={onPrev} disabled={!hasPrev}>
        ← Prev
      </button>
      <span className="page-indicator">Page {page}</span>
      <button className="btn ghost small" onClick={onNext} disabled={!hasNext}>
        Next →
      </button>
    </div>
  );
}

export function AutoRefreshToggle({ enabled, onToggle, seconds = 5 }) {
  return (
    <button
      className={"btn ghost small refresh-toggle" + (enabled ? " on" : "")}
      onClick={onToggle}
      title={enabled ? "Live: auto-refreshing" : "Enable live auto-refresh"}
    >
      <span className={"live-dot" + (enabled ? " pulsing" : "")} />
      {enabled ? `Live · ${seconds}s` : "Live off"}
    </button>
  );
}
