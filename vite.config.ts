import { fileURLToPath, URL } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// In development the browser talks to Vite, which forwards API calls to the
// FastAPI backend. This avoids CORS entirely. In production, set
// VITE_API_BASE_URL (and CORS_ALLOW_ORIGINS on the backend) or serve both
// behind one reverse proxy.
const backend = process.env.VITE_DEV_PROXY_TARGET ?? "http://localhost:8000";
const proxy = { "/api": backend, "/health": backend };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
  test: { environment: "jsdom", globals: true, include: ["src/**/*.test.{ts,tsx}"] },
});
