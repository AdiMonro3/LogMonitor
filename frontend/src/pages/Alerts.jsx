// Alerts: delivery log of notifications fired for anomalies, filterable by status.

import { useEffect, useState, useCallback } from "react";
import { api } from "../lib/api.js";
import { usePagination } from "../lib/hooks.js";
import { Page, Badge, Empty, ErrorNote, TableSkeleton, fmtTime } from "../components/ui.jsx";
import { Pagination } from "../components/controls.jsx";

const STATUSES = ["", "PENDING", "SENT", "FAILED"];

export default function Alerts() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState("");
  const pg = usePagination(50);
  const { onLoaded, reset } = pg;

  const load = useCallback(async () => {
    setError(null);
    try {
      const data = await api.listAlerts({ status: status || undefined, limit: pg.limit, offset: pg.offset });
      setItems(data);
      onLoaded(data.length);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [status, pg.limit, pg.offset, onLoaded]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  useEffect(() => {
    reset();
  }, [status, reset]);

  return (
    <Page
      title="Alerts"
      subtitle="Notifications dispatched to Slack for detected anomalies."
      actions={
        <button className="btn ghost" onClick={load}>
          Refresh
        </button>
      }
    >
      <div className="toolbar">
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s || "All statuses"}
            </option>
          ))}
        </select>
      </div>

      <ErrorNote error={error} />
      {loading ? (
        <TableSkeleton rows={6} cols={6} />
      ) : items.length === 0 ? (
        <Empty>No alerts yet.</Empty>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Created</th>
              <th>Status</th>
              <th>Channel</th>
              <th>Target</th>
              <th>Sent</th>
              <th>Error</th>
            </tr>
          </thead>
          <tbody>
            {items.map((al) => (
              <tr key={al.id}>
                <td className="mono nowrap">{fmtTime(al.created_at)}</td>
                <td>
                  <Badge kind="status" value={al.status} />
                </td>
                <td className="mono">{al.channel}</td>
                <td className="muted">{al.target}</td>
                <td className="mono nowrap">{fmtTime(al.sent_at)}</td>
                <td className="msg error-cell">{al.error || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {!loading && items.length > 0 && (
        <Pagination page={pg.page} hasPrev={pg.hasPrev} hasNext={pg.hasNext} onPrev={pg.prev} onNext={pg.next} />
      )}
    </Page>
  );
}
