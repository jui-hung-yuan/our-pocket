import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development the API runs beside Vite (make app); later FastAPI serves the built app (D-045).
  // API_URL points it elsewhere, e.g. a second API on another port against the test database.
  server: { proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" } },
});
