// Anomalies: list of AI-detected issues, with a click-through detail drawer that
// shows the contributing logs and any alerts fired.

import { useEffect, useState, useCallback } from "react";
import { api } from "../lib/api.js";
import { rangeToBounds } from "../lib/time.js";
import { usePagination } from "../lib/hooks.js";
import { Page, Badge, Empty, ErrorNote, TableSkeleton, Spinner, fmtTime } from "../components/ui.jsx";
import { TimeRangePicker, Pagination } from "../components/controls.jsx";

export default function Anomalies() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState(null);
  const [range, setRange] = useState("7d");
  const pg = usePagination(50);
  const { onLoaded, reset } = pg;

  const load = useCallback(async () => {
    setError(null);
    try {
      const { start, end } = rangeToBounds(range);
      const data = await api.listAnomalies({ start, end, limit: pg.limit, offset: pg.offset });
      setItems(data);
      onLoaded(data.length);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [range, pg.limit, pg.offset, onLoaded]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  useEffect(() => {
    reset();
  }, [range, reset]);

  return (
    <Page
      title="Anomalies"
      subtitle="Detected by the background AI scan (runs when Anthropic is configured)."
      actions={
        <div className="control-cluster">
          <TimeRangePicker value={range} onChange={setRange} />
          <button className="btn ghost" onClick={load}>Refresh</button>
        </div>
      }
    >
      <ErrorNote error={error} />
      {loading ? (
        <TableSkeleton rows={6} cols={5} />
      ) : items.length === 0 ? (
        <Empty>
          No anomalies yet. They appear once the detector flags a service.
        </Empty>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Detected</th>
              <th>Severity</th>
              <th>Service</th>
              <th>Confidence</th>
              <th>Summary</th>
            </tr>
          </thead>
          <tbody>
            {items.map((a) => (
              <tr
                key={a.id}
                className="clickable"
                onClick={() => setSelected(a.id)}
              >
                <td className="mono nowrap">{fmtTime(a.detected_at)}</td>
                <td>
                  <Badge kind="sev" value={a.severity} />
                </td>
                <td className="mono">{a.service}</td>
                <td>{Math.round(a.confidence * 100)}%</td>
                <td className="msg">{a.summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {!loading && items.length > 0 && (
        <Pagination page={pg.page} hasPrev={pg.hasPrev} hasNext={pg.hasNext} onPrev={pg.prev} onNext={pg.next} />
      )}

      {selected != null && (
        <AnomalyDrawer id={selected} onClose={() => setSelected(null)} />
      )}
    </Page>
  );
}

function AnomalyDrawer({ id, onClose }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getAnomaly(id).then(setData).catch(setError);
  }, [id]);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()}>
        <button className="drawer-close" onClick={onClose}>
          ✕
        </button>
        <ErrorNote error={error} />
        {!data ? (
          <Spinner />
        ) : (
          <>
            <h2>
              <Badge kind="sev" value={data.severity} /> {data.service}
            </h2>
            <p className="subtitle">{data.summary}</p>
            <dl className="kv">
              <dt>Confidence</dt>
              <dd>{Math.round(data.confidence * 100)}%</dd>
              <dt>Detected</dt>
              <dd>{fmtTime(data.detected_at)}</dd>
            </dl>

            <h3>Contributing logs ({data.logs.length})</h3>
            <div className="log-list">
              {data.logs.map((log) => (
                <div key={log.id} className="log-line">
                  <Badge kind="level" value={log.level} />
                  <span className="mono muted">{fmtTime(log.timestamp)}</span>
                  <span>{log.message}</span>
                </div>
              ))}
            </div>

            <h3>Alerts ({data.alerts.length})</h3>
            {data.alerts.length === 0 ? (
              <Empty>No alerts fired.</Empty>
            ) : (
              <div className="log-list">
                {data.alerts.map((al) => (
                  <div key={al.id} className="log-line">
                    <Badge kind="status" value={al.status} />
                    <span className="mono">{al.channel}</span>
                    <span className="muted">{al.target}</span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </aside>
    </div>
  );
}
