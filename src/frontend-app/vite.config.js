import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The Brick Studio part catalogue (real part shapes, colours) is the compiler's own vendored file, imported from
// where it lives rather than copied: src/compiler/studio/engine. In the container it is copied to the same relative
// place (/compiler/studio/engine) from compose's `engine` build context. See src/viewer/parts.js.
const ENGINE_DIR = fileURLToPath(new URL("../compiler/studio/engine", import.meta.url));

// Port 3000 in development, the same port compose maps the container to, so the API's CORS list
// (ALLOWED_ORIGINS) covers both.
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@engine": ENGINE_DIR } },
  server: { port: 3000, strictPort: true, fs: { allow: [".", ENGINE_DIR] } },
  preview: { port: 3000, strictPort: true },
});
