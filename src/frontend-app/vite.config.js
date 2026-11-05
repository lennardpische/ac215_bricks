import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Port 3000 in development, the same port compose maps the container to, so the API's CORS list
// (ALLOWED_ORIGINS) covers both.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000, strictPort: true },
  preview: { port: 3000, strictPort: true },
});
