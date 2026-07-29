// Logs explorer: filterable, paginated, optionally live-tailing table over a
// selectable time range, plus an ingest panel (single, batch, or seed demo data).

import { useEffect, useState, useCallback } from "react";
import { api } from "../lib/api.js";
import { rangeToBounds } from "../lib/time.js";
import { useAutoRefresh, usePagination } from "../lib/hooks.js";
import { Page, Badge, Empty, ErrorNote, TableSkeleton, fmtTime } from "../components/ui.jsx";
import { TimeRangePicker, Pagination, AutoRefreshToggle } from "../components/controls.jsx";

const LEVELS = ["", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];
const REFRESH_SECONDS = 5;

export default function Logs() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filters, setFilters] = useState({ level: "", source: "" });
  const [range, setRange] = useState("24h");
  const [live, setLive] = useState(false);
  const [showIngest, setShowIngest] = useState(false);
  const pg = usePagination(50);
  const { onLoaded, reset } = pg;

  const load = useCallback(async () => {
    setError(null);
    try {
      const { start, end } = rangeToBounds(range);
      const data = await api.listLogs({
        level: filters.level || undefined,
        source: filters.source || undefined,
        start,
        end,
        limit: pg.limit,
        offset: pg.offset,
      });
      setLogs(data);
      onLoaded(data.length);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [filters, range, pg.limit, pg.offset, onLoaded]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  // Reset to page 1 whenever the filters or range change.
  useEffect(() => {
    reset();
  }, [filters, range, reset]);

  // Live tail: poll and snap back to the first page so newest logs stay visible.
  useAutoRefresh(() => {
    if (pg.offset !== 0) reset();
    else load();
  }, REFRESH_SECONDS * 1000, live);

  return (
    <Page
      title="Logs"
      subtitle="Everything your services have shipped, newest first."
      actions={
        <div className="control-cluster">
          <AutoRefreshToggle enabled={live} onToggle={() => setLive((s) => !s)} seconds={REFRESH_SECONDS} />
          <button className="btn primary" onClick={() => setShowIngest((s) => !s)}>
            {showIngest ? "Close" : "+ Ingest"}
          </button>
        </div>
      }
    >
      {showIngest && <IngestPanel onDone={load} />}

      <div className="toolbar">
        <TimeRangePicker value={range} onChange={setRange} />
        <select value={filters.level} onChange={(e) => setFilters((f) => ({ ...f, level: e.target.value }))}>
          {LEVELS.map((l) => (
            <option key={l} value={l}>{l || "All levels"}</option>
          ))}
        </select>
        <input
          placeholder="Filter by source…"
          value={filters.source}
          onChange={(e) => setFilters((f) => ({ ...f, source: e.target.value }))}
        />
        <button className="btn ghost" onClick={load}>Refresh</button>
      </div>

      <ErrorNote error={error} />
      {loading ? (
        <TableSkeleton rows={8} cols={4} />
      ) : logs.length === 0 ? (
        <Empty>No logs match. Ingest one — or seed demo data — to get started.</Empty>
      ) : (
        <>
          <table className="table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Level</th>
                <th>Source</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id}>
                  <td className="mono nowrap">{fmtTime(log.timestamp)}</td>
                  <td><Badge kind="level" value={log.level} /></td>
                  <td className="mono">{log.source}</td>
                  <td className="msg">{log.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination page={pg.page} hasPrev={pg.hasPrev} hasNext={pg.hasNext} onPrev={pg.prev} onNext={pg.next} />
        </>
      )}
    </Page>
  );
}

function IngestPanel({ onDone }) {
  const [source, setSource] = useState("");
  const [level, setLevel] = useState("INFO");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [note, setNote] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      const messages = text.split("\n").map((m) => m.trim()).filter(Boolean);
      if (messages.length === 0) return;
      const now = Date.now();
      const logs = messages.map((message, i) => ({
        timestamp: new Date(now - (messages.length - i) * 1000).toISOString(),
        level,
        source,
        message,
      }));
      if (logs.length === 1) await api.ingestLog(logs[0]);
      else await api.ingestBatch(logs);
      setText("");
      setNote(`Sent ${logs.length} log${logs.length > 1 ? "s" : ""}.`);
      onDone();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  async function seed() {
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      const logs = buildDemoLogs();
      await api.ingestBatch(logs);
      setNote(`Seeded ${logs.length} demo logs across the last hour.`);
      onDone();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card ingest-form" onSubmit={submit}>
      <div className="ingest-row">
        <input placeholder="source (e.g. auth-service)" value={source} onChange={(e) => setSource(e.target.value)} />
        <select value={level} onChange={(e) => setLevel(e.target.value)}>
          {LEVELS.filter(Boolean).map((l) => (
            <option key={l} value={l}>{l}</option>
          ))}
        </select>
      </div>
      <textarea
        className="ingest-textarea"
        placeholder="One log message per line — sent as a batch."
        rows={4}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      {note && <div className="ok-note">{note}</div>}
      <ErrorNote error={error} />
      <div className="ingest-actions">
        <button className="btn primary" disabled={busy || !source || !text.trim()}>
          {busy ? "Sending…" : "Send logs"}
        </button>
        <button type="button" className="btn ghost" disabled={busy} onClick={seed} title="Ingest a realistic burst to populate the dashboard">
          ✨ Seed demo data
        </button>
      </div>
    </form>
  );
}

// A realistic burst spread over the last hour, including an auth-service error
// spike — handy for populating the dashboard charts and (with AI configured)
// tripping the anomaly detector.
function buildDemoLogs() {
  const now = Date.now();
  const services = ["auth-service", "billing", "api-gateway", "worker"];
  const infoMsgs = ["request handled", "user login ok", "cache hit", "job completed", "healthcheck ok"];
  const errMsgs = ["token validation failed: expired signature", "connection pool exhausted", "upstream 503", "timeout after 30s"];
  const logs = [];
  for (let i = 0; i < 120; i++) {
    const t = now - Math.floor(Math.random() * 60 * 60_000);
    const spike = Math.random() < 0.25; // a chunk of auth errors
    const source = spike ? "auth-service" : services[Math.floor(Math.random() * services.length)];
    const isError = spike || Math.random() < 0.12;
    logs.push({
      timestamp: new Date(t).toISOString(),
      level: isError ? (Math.random() < 0.3 ? "CRITICAL" : "ERROR") : Math.random() < 0.15 ? "WARNING" : "INFO",
      source,
      message: isError ? errMsgs[Math.floor(Math.random() * errMsgs.length)] : infoMsgs[Math.floor(Math.random() * infoMsgs.length)],
    });
  }
  return logs.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
}
