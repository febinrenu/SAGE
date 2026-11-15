import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV !== "production";

/**
 * Content Security Policy. Scripts and styles need 'unsafe-inline' because the framework streams
 * inline script payloads and per-request nonces would turn every page dynamic (no partial
 * prerendering). Everything else is locked to this origin: the browser only ever talks to the
 * BFF under /api/sage, never to the Django API or a model provider directly.
 */
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "worker-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=(), usb=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

// The recorded demo (NEXT_PUBLIC_SAGE_DEMO=1) replays API responses from files on disk; they must
// travel with every server function, since no API runs behind it.
const demo = process.env.NEXT_PUBLIC_SAGE_DEMO === "1";

const nextConfig: NextConfig = {
  // A self-contained server bundle for the Docker image.
  output: "standalone",
  ...(demo ? { outputFileTracingIncludes: { "/**": ["./demo-snapshot/**/*"] } } : {}),
  // A second build folder lets a preview build run beside a running copy of the app.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  poweredByHeader: false,
  cacheComponents: true,
  partialPrefetching: true,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
