import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// port 5173 is the origin the API allows (CORS_ORIGINS)
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
