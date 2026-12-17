import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // The dev server is reached through a tunnel whose hostname is not known in advance.
  server: { allowedHosts: true },
});
