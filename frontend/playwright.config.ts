import { defineConfig, devices } from "@playwright/test";

/**
 * Browser journeys against the real stack: the Django API (deterministic extractive profile)
 * and the production build of the web app. Start the API first (`make serve` or Docker
 * Compose); the web server is started here unless one is already running on the port.
 *
 * The full journeys run on desktop; every viewport project runs the layout checks
 * (no horizontal overflow, no console errors, accessibility) on every route.
 */
const port = Number(process.env.E2E_PORT ?? 3000);
const baseURL = process.env.E2E_BASE_URL ?? `http://127.0.0.1:${port}`;

const viewports = [
  { name: "laptop-1280", viewport: { width: 1280, height: 800 } },
  { name: "tablet-1024l", viewport: { width: 1024, height: 768 } },
  { name: "tablet-768p", viewport: { width: 768, height: 1024 } },
  { name: "mobile-390", viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true },
  { name: "mobile-360", viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true },
];

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    launchOptions: { args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] },
  },
  projects: [
    { name: "desktop-1440", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    ...viewports.map(({ name, ...use }) => ({
      name,
      testMatch: /layout\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], ...use },
    })),
    {
      name: "reduced-motion",
      testMatch: /(layout|landing)\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 }, contextOptions: { reducedMotion: "reduce" } },
    },
  ],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: `pnpm start -p ${port}`,
        url: `${baseURL}/api/sage/health`,
        reuseExistingServer: true,
        timeout: 120_000,
      },
});
