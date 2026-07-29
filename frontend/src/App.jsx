// App shell: sidebar navigation + routed page outlet. When no API key is set,
// every page redirects to /connect so the user onboards first.

import { NavLink, Outlet, useLocation, Navigate } from "react-router-dom";
import { useAuth } from "./lib/auth.jsx";

const NAV = [
  { to: "/dashboard", label: "Overview", icon: "▚" },
  { to: "/logs", label: "Logs", icon: "≡" },
  { to: "/search", label: "Search", icon: "⌕" },
  { to: "/anomalies", label: "Anomalies", icon: "⚠" },
  { to: "/alerts", label: "Alerts", icon: "🔔" },
  { to: "/settings", label: "Settings", icon: "⚙" },
];

export default function App() {
  const { connected, disconnect } = useAuth();
  const location = useLocation();

  // Gate the app behind onboarding, except the /connect page itself.
  if (!connected && location.pathname !== "/connect") {
    return <Navigate to="/connect" replace />;
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-dot" />
          LogMonitor
        </div>
        {connected ? (
          <nav className="nav">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => "nav-item" + (isActive ? " active" : "")}
              >
                <span className="nav-icon">{item.icon}</span>
                {item.label}
              </NavLink>
            ))}
          </nav>
        ) : (
          <div className="nav-hint">Connect a tenant to begin</div>
        )}
        {connected && (
          <button className="btn ghost disconnect" onClick={disconnect}>
            Disconnect
          </button>
        )}
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
