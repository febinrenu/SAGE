import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      // `server-only` throws outside a server bundle; unit tests exercise server modules directly.
      "server-only": fileURLToPath(new URL("./tests/support/server-only.ts", import.meta.url)),
    },
  },
  test: {
    environment: "jsdom",
    include: ["tests/{unit,bff,components}/**/*.test.{ts,tsx}"],
    setupFiles: ["tests/support/setup.ts"],
    pool: "threads",
    maxWorkers: 1,
    coverage: {
      provider: "v8",
      include: ["src/lib/**", "src/features/**", "src/components/**"],
      exclude: ["src/lib/api/schema.d.ts"],
      reporter: ["text-summary"],
      // Screens are also covered end to end in the browser; this floor stops silent erosion.
      thresholds: { lines: 78, statements: 76, functions: 68, branches: 65 },
    },
  },
});
