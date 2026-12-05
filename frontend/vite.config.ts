/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // In dev, /api is proxied to Django so no CORS setup is needed locally.
    proxy: { "/api": "http://127.0.0.1:8000" },
    // api.ts imports the example JSON from ../contracts (mock mode).
    fs: { allow: [".."] },
  },
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "http://localhost" } },
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
  },
});
