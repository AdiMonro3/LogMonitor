// Natural-language log search. Sends the query to /search, which either does
// semantic (pgvector) ranking or Claude NL->filters, and shows which mode ran
// plus the structured filters it inferred.

import { useState } from "react";
import { api } from "../lib/api.js";
import { Page, Badge, Empty, ErrorNote, Spinner, fmtTime } from "../components/ui.jsx";

export default function Search() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function run(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await api.search(query, 50);
      setResult(res);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page
      title="Search"
      subtitle="Ask in plain English — e.g. “500 errors from auth yesterday”."
    >
      <form className="search-bar" onSubmit={run}>
        <input
          placeholder="Describe what you're looking for…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          required
        />
        <button className="btn primary" disabled={loading || !query.trim()}>
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      <ErrorNote error={error} />
      {loading && <Spinner />}

      {result && (
        <>
          <div className="search-meta">
            <span>
              mode: <Badge kind="mode" value={result.mode} />
            </span>
            {result.filters && Object.keys(result.filters).length > 0 && (
              <span className="mono filters">
                filters: {JSON.stringify(result.filters)}
              </span>
            )}
            <span className="muted">{result.results.length} results</span>
          </div>

          {result.results.length === 0 ? (
            <Empty>No matching logs.</Empty>
          ) : (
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
                {result.results.map((log) => (
                  <tr key={log.id}>
                    <td className="mono nowrap">{fmtTime(log.timestamp)}</td>
                    <td>
                      <Badge kind="level" value={log.level} />
                    </td>
                    <td className="mono">{log.source}</td>
                    <td className="msg">{log.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </Page>
  );
}
