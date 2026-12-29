import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const TOKEN_FILE = path.resolve(__dirname, "../../data/local/.session_token");

function readSessionToken(): string | null {
  try {
    const val = fs.readFileSync(TOKEN_FILE, "utf-8").trim();
    return val || null;
  } catch {
    return null;
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: process.env.VITE_API_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
        // Inject ephemeral per-launch token strictly server-side (never enters browser JS!)
        configure: (proxy) => {
          proxy.on("proxyReq", (proxyReq) => {
            const token = readSessionToken();
            if (token) {
              proxyReq.setHeader("X-AURA-Token", token);
            }
          });
        },
      },
    },
  },
});
