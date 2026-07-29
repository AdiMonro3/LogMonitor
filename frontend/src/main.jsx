import React, { Suspense, lazy } from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter, RouterProvider, Navigate } from "react-router-dom";

import { AuthProvider } from "./lib/auth.jsx";
import { Spinner } from "./components/ui.jsx";
import App from "./App.jsx";
import Connect from "./pages/Connect.jsx";
// Code-split the chart-heavy dashboard (recharts) out of the initial bundle.
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
import Logs from "./pages/Logs.jsx";
import Search from "./pages/Search.jsx";
import Anomalies from "./pages/Anomalies.jsx";
import Alerts from "./pages/Alerts.jsx";
import Settings from "./pages/Settings.jsx";
import "./styles.css";

const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: "connect", element: <Connect /> },
      {
        path: "dashboard",
        element: (
          <Suspense fallback={<Spinner />}>
            <Dashboard />
          </Suspense>
        ),
      },
      { path: "logs", element: <Logs /> },
      { path: "search", element: <Search /> },
      { path: "anomalies", element: <Anomalies /> },
      { path: "alerts", element: <Alerts /> },
      { path: "settings", element: <Settings /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  </React.StrictMode>
);
