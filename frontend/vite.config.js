import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The browser talks only to this dev server. Requests to /api/... are forwarded to the
// backend, so the browser sees ONE website (same origin) and login cookies just work.
const target = process.env.API_PROXY_TARGET || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    watch: { usePolling: true, interval: 300 }, // needed for file changes to show up in Docker on Windows
    proxy: {
      "/api": { target, changeOrigin: true, rewrite: (path) => path.replace(/^\/api/, "") },
    },
  },
  test: { environment: "node" },
});
