// Thin fetch wrapper around the LogMonitor backend.
//
// The API base comes from VITE_API_BASE (build/dev env), defaulting to the local
// backend. The tenant's API key is read from localStorage on every call and sent
// as the `X-API-Key` header — the same credential the backend derives the tenant
// from. A non-2xx response is turned into a thrown `ApiError` carrying the
// backend's `detail` message so pages can show it.

export const API_BASE =
  import.meta.env.VITE_API_BASE?.replace(/\/$/, "") || "http://localhost:8000";

const KEY_STORAGE = "logmonitor.apiKey";

export function getApiKey() {
  return localStorage.getItem(KEY_STORAGE) || "";
}

export function setApiKey(key) {
  if (key) localStorage.setItem(KEY_STORAGE, key);
  else localStorage.removeItem(KEY_STORAGE);
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `Request failed (${status})`);
    this.status = status;
    this.detail = detail;
  }
}

async function request(method, path, { body, auth = true, query } = {}) {
  const url = new URL(API_BASE + path);
  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
    }
  }

  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const key = getApiKey();
    if (key) headers["X-API-Key"] = key;
  }

  const resp = await fetch(url, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (resp.status === 204) return null;

  let data = null;
  const text = await resp.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!resp.ok) {
    const detail =
      (data && (data.detail || data.message)) ||
      (typeof data === "string" ? data : `Request failed (${resp.status})`);
    throw new ApiError(resp.status, detail);
  }
  return data;
}

export const api = {
  // --- Auth / onboarding ---
  registerTenant: (payload) =>
    request("POST", "/tenants", { body: payload, auth: false }),
  me: () => request("GET", "/tenants/me"),

  // --- API keys ---
  listApiKeys: () => request("GET", "/api-keys"),
  createApiKey: (name) => request("POST", "/api-keys", { body: { name } }),
  revokeApiKey: (id) => request("DELETE", `/api-keys/${id}`),

  // --- Logs ---
  ingestLog: (log) => request("POST", "/ingest", { body: log }),
  ingestBatch: (logs) => request("POST", "/ingest/batch", { body: { logs } }),
  listLogs: (filters) => request("GET", "/logs", { query: filters }),

  // --- Search ---
  search: (query, limit = 50) =>
    request("POST", "/search", { body: { query, limit } }),

  // --- Anomalies & alerts ---
  listAnomalies: (filters) =>
    request("GET", "/anomalies", { query: filters }),
  getAnomaly: (id) => request("GET", `/anomalies/${id}`),
  listAlerts: (filters) => request("GET", "/alerts", { query: filters }),
};
