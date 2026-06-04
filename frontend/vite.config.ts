import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy API + WS + media to the backend so the SPA and API share an origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Accept requests forwarded by the Cloudflare tunnel (any hostname).
    allowedHosts: true,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/ws": { target: "ws://localhost:8000", ws: true },
      "/media": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
