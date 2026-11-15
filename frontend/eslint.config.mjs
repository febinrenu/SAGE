import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const landingOnly = ["three", "three/*", "@react-three/*", "gsap", "gsap/*", "lenis", "@/landing/*"];

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    // A leading underscore marks a value that is deliberately unused (e.g. omitted by destructuring).
    rules: {
      "@typescript-eslint/no-unused-vars": [
        "warn",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" },
      ],
    },
  },
  {
    // The workspace never loads the landing page's 3D, scroll or animation libraries.
    files: ["src/app/(app)/**", "src/features/**", "src/components/**"],
    rules: {
      "no-restricted-imports": ["error", { patterns: [{ group: landingOnly, message: "Landing-only dependency." }] }],
    },
  },
  {
    // The landing page uses GSAP for motion; Motion and the workspace features stay out of it.
    files: ["src/landing/**"],
    rules: {
      "no-restricted-imports": [
        "error",
        { patterns: [{ group: ["motion", "motion/*", "@/features/*"], message: "Workspace-only dependency." }] },
      ],
    },
  },
  {
    // three.js objects are mutated every frame inside useFrame, outside React's render; that is
    // how the renderer works, not shared React state.
    files: ["src/landing/scene/**"],
    rules: { "react-hooks/immutability": "off" },
  },
  {
    // Playwright fixtures receive a callback named `use`; it is not a React hook.
    files: ["tests/e2e/**"],
    rules: { "react-hooks/rules-of-hooks": "off" },
  },
  globalIgnores([".next/**", ".next-*/**", "out/**", "build/**", "next-env.d.ts", "coverage/**", "playwright-report/**", "test-results/**"]),
]);

export default eslintConfig;
