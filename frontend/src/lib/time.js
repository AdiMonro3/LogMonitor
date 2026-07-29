// Time-range presets and client-side aggregation helpers.
//
// The backend exposes raw, filtered log reads (no aggregation endpoint), so the
// dashboard fetches recent logs and buckets them here for charting.

export const RANGES = [
  { key: "15m", label: "Last 15m", ms: 15 * 60_000, buckets: 15 },
  { key: "1h", label: "Last 1h", ms: 60 * 60_000, buckets: 20 },
  { key: "24h", label: "Last 24h", ms: 24 * 60 * 60_000, buckets: 24 },
  { key: "7d", label: "Last 7d", ms: 7 * 24 * 60 * 60_000, buckets: 28 },
];

export function getRange(key) {
  return RANGES.find((r) => r.key === key) || RANGES[2];
}

// Convert a range key into ISO {start, end} bounds for the API `start`/`end` params.
export function rangeToBounds(key) {
  const { ms } = getRange(key);
  const end = new Date();
  const start = new Date(end.getTime() - ms);
  return { start: start.toISOString(), end: end.toISOString() };
}

const ERROR_LEVELS = new Set(["ERROR", "CRITICAL"]);

// Bucket logs into an evenly-spaced time series over the range, counting total
// and error+critical logs per bucket. Returns points ready for a Recharts axis.
export function bucketByTime(logs, rangeKey) {
  const { ms, buckets } = getRange(rangeKey);
  const end = Date.now();
  const start = end - ms;
  const width = ms / buckets;

  const series = Array.from({ length: buckets }, (_, i) => {
    const t = start + i * width;
    return { t, label: formatBucketLabel(t, rangeKey), total: 0, errors: 0 };
  });

  for (const log of logs) {
    const ts = new Date(log.timestamp).getTime();
    if (Number.isNaN(ts) || ts < start || ts > end) continue;
    let idx = Math.floor((ts - start) / width);
    if (idx >= buckets) idx = buckets - 1;
    if (idx < 0) continue;
    series[idx].total += 1;
    if (ERROR_LEVELS.has(log.level)) series[idx].errors += 1;
  }
  return series;
}

function formatBucketLabel(t, rangeKey) {
  const d = new Date(t);
  if (rangeKey === "7d") {
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }
  return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

// Count logs per level (for the level-distribution chart).
export function countByLevel(logs) {
  const order = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"];
  const counts = Object.fromEntries(order.map((l) => [l, 0]));
  for (const log of logs) {
    if (log.level in counts) counts[log.level] += 1;
  }
  return order.map((level) => ({ level, count: counts[level] }));
}

// Top-N sources by log volume (for the top-sources chart).
export function topSources(logs, n = 6) {
  const counts = new Map();
  for (const log of logs) {
    counts.set(log.source, (counts.get(log.source) || 0) + 1);
  }
  return [...counts.entries()]
    .map(([source, count]) => ({ source, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, n);
}

export function errorRate(logs) {
  if (logs.length === 0) return 0;
  const errors = logs.filter((l) => ERROR_LEVELS.has(l.level)).length;
  return errors / logs.length;
}
