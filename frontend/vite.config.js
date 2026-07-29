import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server runs on 5173 (whitelisted in the backend's CORS_ORIGINS).
// The API base URL is read at runtime from VITE_API_BASE (see src/lib/api.js),
// defaulting to the local backend on :8000.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.js",
  },
});
