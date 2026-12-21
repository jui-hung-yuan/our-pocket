import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development the API runs beside Vite (make app); later FastAPI serves the built app (D-045).
  // API_URL points it elsewhere, e.g. a second API on another port against the test database.
  // strictPort: with 5173 taken, fail rather than move, so the browser agents never land on
  // another app than the one make app-demo started (D-059).
  server: { strictPort: true, proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" } },
  // West of UTC, a date parsed as UTC midnight lands on the day before: tests must see that.
  test: { env: { TZ: "America/Los_Angeles" } },
});
