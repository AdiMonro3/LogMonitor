// Settings: show the current tenant, manage API keys (list / create / revoke).

import { useEffect, useState } from "react";
import { api } from "../lib/api.js";
import { API_BASE } from "../lib/api.js";
import { Page, Badge, Empty, ErrorNote, Spinner, fmtTime } from "../components/ui.jsx";

export default function Settings() {
  const [tenant, setTenant] = useState(null);
  const [keys, setKeys] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [newName, setNewName] = useState("");
  const [freshKey, setFreshKey] = useState(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [t, k] = await Promise.all([api.me(), api.listApiKeys()]);
      setTenant(t);
      setKeys(k);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function create(e) {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.createApiKey(newName || "new-key");
      setFreshKey(res.key);
      setNewName("");
      load();
    } catch (err) {
      setError(err);
    }
  }

  async function revoke(id) {
    setError(null);
    try {
      await api.revokeApiKey(id);
      load();
    } catch (err) {
      setError(err);
    }
  }

  return (
    <Page title="Settings" subtitle="Tenant and API key management.">
      <ErrorNote error={error} />
      {loading ? (
        <Spinner />
      ) : (
        <>
          <div className="card">
            <h3>Tenant</h3>
            {tenant && (
              <dl className="kv">
                <dt>Name</dt>
                <dd>{tenant.name}</dd>
                <dt>Slug</dt>
                <dd className="mono">{tenant.slug}</dd>
                <dt>Plan</dt>
                <dd>{tenant.plan}</dd>
                <dt>API base</dt>
                <dd className="mono muted">{API_BASE}</dd>
              </dl>
            )}
          </div>

          <div className="card">
            <h3>API keys</h3>
            {freshKey && (
              <div className="key-reveal inline">
                <p className="subtitle">New key (shown once):</p>
                <code className="key-value">{freshKey}</code>
              </div>
            )}
            <form className="ingest-row" onSubmit={create}>
              <input
                placeholder="key name (e.g. ci-pipeline)"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <button className="btn primary">Create key</button>
            </form>

            {keys.length === 0 ? (
              <Empty>No keys.</Empty>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Prefix</th>
                    <th>Status</th>
                    <th>Last used</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {keys.map((k) => (
                    <tr key={k.id}>
                      <td>{k.name}</td>
                      <td className="mono">{k.prefix}…</td>
                      <td>
                        <Badge
                          kind="status"
                          value={k.revoked ? "FAILED" : "SENT"}
                        />
                        {k.revoked ? " revoked" : " active"}
                      </td>
                      <td className="mono nowrap">{fmtTime(k.last_used_at)}</td>
                      <td>
                        {!k.revoked && (
                          <button
                            className="btn ghost small"
                            onClick={() => revoke(k.id)}
                          >
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </Page>
  );
}
