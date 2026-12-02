import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin } from "vite";

// The built page may load only its own files. Added at build time only: the dev
// server needs inline scripts for hot reload. `apiOrigin` is set when the API
// lives on another host (VITE_API_BASE_URL).
function contentSecurityPolicy(apiOrigin: string): Plugin {
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self'",
    "font-src 'self'",
    ["connect-src 'self'", apiOrigin].filter(Boolean).join(" "),
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
  return {
    name: "almanac-content-security-policy",
    apply: "build",
    transformIndexHtml: () => [
      {
        tag: "meta",
        attrs: { "http-equiv": "Content-Security-Policy", content: policy },
        injectTo: "head-prepend",
      },
    ],
  };
}

// Proxies /api to the FastAPI backend during local dev (`npm run dev`).
// In production one Render web service serves both the API and the built
// frontend, so calls are same-origin (VITE_API_BASE_URL is empty; see
// backend/scripts/build_frontend.py).
export default defineConfig(({ mode }) => {
  const base = loadEnv(mode, ".").VITE_API_BASE_URL;
  const apiOrigin = base?.startsWith("http") ? new URL(base).origin : "";
  return {
    plugins: [react(), contentSecurityPolicy(apiOrigin)],
    // No data: URLs, which the policy would block.
    build: { assetsInlineLimit: 0 },
    server: {
      proxy: {
        "/api": "http://localhost:8000",
      },
    },
  };
});
