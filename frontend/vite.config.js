import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Saat pengembangan, permintaan /api dan /uploads diteruskan ke backend FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/uploads": "http://localhost:8000",
    },
  },
});
