import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development the API runs beside Vite (make app); later FastAPI serves the built app (D-045).
  server: { proxy: { "/api": "http://localhost:8000" } },
});
