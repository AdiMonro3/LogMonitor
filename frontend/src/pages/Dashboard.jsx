// Overview dashboard — the signature "mini Datadog" screen. Fetches recent logs,
// anomalies and alerts for the selected time range, aggregates them client-side,
// and renders stat cards + charts. Supports a time-range picker and live
// auto-refresh polling.

import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from "recharts";

import { api } from "../lib/api.js";
import { rangeToBounds, bucketByTime, countByLevel, topSources, errorRate } from "../lib/time.js";
import { useAutoRefresh } from "../lib/hooks.js";
import { Page, Badge, StatCard, Skeleton, ErrorNote, fmtTime } from "../components/ui.jsx";
import { TimeRangePicker, AutoRefreshToggle } from "../components/controls.jsx";

const REFRESH_SECONDS = 5;
const LEVEL_COLORS = {
  DEBUG: "#8b949e",
  INFO: "#4c8dff",
  WARNING: "#d29922",
  ERROR: "#f85149",
  CRITICAL: "#b62324",
};

export default function Dashboard() {
  const [range, setRange] = useState("24h");
  const [live, setLive] = useState(false);
  const [data, setData] = useState(null); // { logs, anomalies, alerts }
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setError(null);
    try {
      const { start, end } = rangeToBounds(range);
      const [logs, anomalies, alerts] = await Promise.all([
        api.listLogs({ start, end, limit: 1000 }),
        api.listAnomalies({ start, end, limit: 100 }),
        api.listAlerts({ limit: 100 }),
      ]);
      setData({ logs, anomalies, alerts });
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [range]);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load]);

  useAutoRefresh(load, REFRESH_SECONDS * 1000, live);

  return (
    <Page
      title="Overview"
      subtitle="Live health of everything your services are shipping."
      actions={
        <div className="control-cluster">
          <AutoRefreshToggle enabled={live} onToggle={() => setLive((v) => !v)} seconds={REFRESH_SECONDS} />
          <TimeRangePicker value={range} onChange={setRange} />
        </div>
      }
    >
      <ErrorNote error={error} />
      {loading || !data ? (
        <DashboardSkeleton />
      ) : (
        <DashboardBody data={data} range={range} />
      )}
    </Page>
  );
}

function DashboardBody({ data, range }) {
  const { logs, anomalies, alerts } = data;
  const series = bucketByTime(logs, range);
  const levels = countByLevel(logs);
  const sources = topSources(logs);
  const rate = errorRate(logs);
  const errorCount = logs.filter((l) => l.level === "ERROR" || l.level === "CRITICAL").length;
  const pendingAlerts = alerts.filter((a) => a.status === "PENDING").length;

  return (
    <>
      <div className="stat-grid">
        <StatCard label="Logs in range" value={logs.length.toLocaleString()} hint={logs.length >= 1000 ? "showing latest 1,000" : "all logs"} />
        <StatCard label="Errors + critical" value={errorCount.toLocaleString()} tone={errorCount ? "danger" : "default"} />
        <StatCard label="Error rate" value={`${(rate * 100).toFixed(1)}%`} tone={rate > 0.2 ? "danger" : rate > 0.05 ? "warn" : "good"} />
        <StatCard label="Anomalies" value={anomalies.length} tone={anomalies.length ? "warn" : "default"} />
        <StatCard label="Alerts pending" value={pendingAlerts} hint={`${alerts.length} total`} />
      </div>

      <div className="card chart-card">
        <div className="chart-head">
          <h3>Log volume</h3>
          <span className="legend">
            <i className="dot total" /> total <i className="dot err" /> errors
          </span>
        </div>
        <ResponsiveContainer width="100%" height={240}>
          <AreaChart data={series} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
            <defs>
              <linearGradient id="gTotal" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#4c8dff" stopOpacity={0.5} />
                <stop offset="100%" stopColor="#4c8dff" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="gErr" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#f85149" stopOpacity={0.5} />
                <stop offset="100%" stopColor="#f85149" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#2a2f38" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: "#8b949e", fontSize: 11 }} interval="preserveStartEnd" minTickGap={28} />
            <YAxis tick={{ fill: "#8b949e", fontSize: 11 }} allowDecimals={false} width={40} />
            <Tooltip contentStyle={TOOLTIP_STYLE} />
            <Area type="monotone" dataKey="total" stroke="#4c8dff" fill="url(#gTotal)" strokeWidth={2} name="total" />
            <Area type="monotone" dataKey="errors" stroke="#f85149" fill="url(#gErr)" strokeWidth={2} name="errors" />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-row">
        <div className="card chart-card">
          <h3>Level distribution</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={levels} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2f38" vertical={false} />
              <XAxis dataKey="level" tick={{ fill: "#8b949e", fontSize: 11 }} />
              <YAxis tick={{ fill: "#8b949e", fontSize: 11 }} allowDecimals={false} width={40} />
              <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "#ffffff08" }} />
              <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                {levels.map((l) => (
                  <Cell key={l.level} fill={LEVEL_COLORS[l.level]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card chart-card">
          <h3>Top sources</h3>
          {sources.length === 0 ? (
            <div className="empty small">No sources yet.</div>
          ) : (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={sources} layout="vertical" margin={{ top: 4, right: 12, left: 8, bottom: 0 }}>
                <XAxis type="number" tick={{ fill: "#8b949e", fontSize: 11 }} allowDecimals={false} />
                <YAxis type="category" dataKey="source" tick={{ fill: "#8b949e", fontSize: 11 }} width={110} />
                <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "#ffffff08" }} />
                <Bar dataKey="count" fill="#4c8dff" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="card">
        <div className="chart-head">
          <h3>Recent anomalies</h3>
          <Link to="/anomalies" className="link">View all →</Link>
        </div>
        {anomalies.length === 0 ? (
          <div className="empty small">No anomalies in this range.</div>
        ) : (
          <table className="table compact">
            <tbody>
              {anomalies.slice(0, 5).map((a) => (
                <tr key={a.id}>
                  <td style={{ width: 90 }}><Badge kind="sev" value={a.severity} /></td>
                  <td className="mono" style={{ width: 150 }}>{a.service}</td>
                  <td className="msg">{a.summary}</td>
                  <td className="mono nowrap muted">{fmtTime(a.detected_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

const TOOLTIP_STYLE = {
  background: "#161b22",
  border: "1px solid #2a2f38",
  borderRadius: 8,
  fontSize: 12,
  color: "#e6edf3",
};

function DashboardSkeleton() {
  return (
    <>
      <div className="stat-grid">
        {Array.from({ length: 5 }).map((_, i) => (
          <div className="stat-card" key={i}>
            <Skeleton w="60%" h={12} />
            <Skeleton w="40%" h={26} style={{ marginTop: 10 }} />
          </div>
        ))}
      </div>
      <div className="card chart-card">
        <Skeleton w="30%" h={14} />
        <Skeleton w="100%" h={220} style={{ marginTop: 14, borderRadius: 8 }} />
      </div>
    </>
  );
}
