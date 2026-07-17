import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Proxies /search and /health to the FastAPI backend (run_api.py, port
// 8000) so the frontend can call relative paths in dev without CORS
// friction, on top of the CORS headers the backend already sends.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/search": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
      "/autocomplete": "http://127.0.0.1:8000",
    },
  },
});
