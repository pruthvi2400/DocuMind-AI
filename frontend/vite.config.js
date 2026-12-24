import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  base: "/app/",
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    proxy: Object.fromEntries(
      ["/library", "/chat", "/health", "/documents"].map((path) => [
        path,
        "http://127.0.0.1:8765",
      ]),
    ),
  },
});
