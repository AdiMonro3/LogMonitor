// Onboarding: either paste an existing API key, or register a brand-new tenant
// (which mints its first key). On success we store the key and enter the app.

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { Page, ErrorNote } from "../components/ui.jsx";

export default function Connect() {
  const { connect } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("register"); // "register" | "key"
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [newKey, setNewKey] = useState(null);

  // register form
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  // key form
  const [key, setKey] = useState("");

  const enter = (k) => {
    connect(k);
    navigate("/dashboard");
  };

  async function handleRegister(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.registerTenant({ name, slug });
      // Show the raw key once, then let the user proceed.
      setNewKey(res.api_key.key);
    } catch (err) {
      setError(err instanceof ApiError ? err : new Error(String(err)));
    } finally {
      setBusy(false);
    }
  }

  async function handleUseKey(e) {
    e.preventDefault();
    enter(key.trim());
  }

  return (
    <Page
      title="Connect to LogMonitor"
      subtitle="Register a new tenant or use an existing API key."
    >
      {newKey ? (
        <div className="card key-reveal">
          <h3>Tenant created 🎉</h3>
          <p className="subtitle">
            This is your API key. It is shown <strong>once</strong> — copy it now.
          </p>
          <code className="key-value">{newKey}</code>
          <button className="btn primary" onClick={() => enter(newKey)}>
            Copy is safe — continue to dashboard
          </button>
        </div>
      ) : (
        <div className="card connect-card">
          <div className="tabs">
            <button
              className={"tab" + (mode === "register" ? " active" : "")}
              onClick={() => setMode("register")}
            >
              New tenant
            </button>
            <button
              className={"tab" + (mode === "key" ? " active" : "")}
              onClick={() => setMode("key")}
            >
              I have a key
            </button>
          </div>

          {mode === "register" ? (
            <form onSubmit={handleRegister} className="form">
              <label>
                Organization name
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Acme Inc"
                  required
                />
              </label>
              <label>
                Slug
                <input
                  value={slug}
                  onChange={(e) =>
                    setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, "-"))
                  }
                  placeholder="acme"
                  pattern="[a-z0-9\-]+"
                  required
                />
              </label>
              <ErrorNote error={error} />
              <button className="btn primary" disabled={busy}>
                {busy ? "Creating…" : "Create tenant"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleUseKey} className="form">
              <label>
                API key
                <input
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                  placeholder="lm_…"
                  required
                />
              </label>
              <ErrorNote error={error} />
              <button className="btn primary" disabled={!key.trim()}>
                Connect
              </button>
            </form>
          )}
        </div>
      )}
    </Page>
  );
}
