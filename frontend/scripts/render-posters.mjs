// Renders the landing page's still posters from the live WebGL scene (used without WebGL or with
// reduced motion). Start the app first, then: node scripts/render-posters.mjs [base-url]
import { fileURLToPath } from "node:url";
import { join } from "node:path";

import { chromium } from "@playwright/test";

const base = process.argv[2] ?? "http://127.0.0.1:3000";
const out = join(fileURLToPath(new URL("..", import.meta.url)), "public", "landing");

const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
try {
  for (const theme of ["light", "dark"]) {
    const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
    await page.addInitScript((t) => localStorage.setItem("sage.v1.preferences", JSON.stringify({ theme: t })), theme);
    await page.goto(`${base}/`, { waitUntil: "networkidle" });
    // Only the scene: hide the page's text and controls.
    await page.addStyleTag({
      content: "main, header, nav, footer, .landing-grain, a, button { visibility: hidden !important; } [role=dialog] { display: none !important; }",
    });
    await page.waitForTimeout(7000);
    await page.screenshot({ path: join(out, `poster-${theme}.jpg`), type: "jpeg", quality: 72 });
    await page.close();
    console.log(`wrote poster-${theme}.jpg`);
  }
} finally {
  await browser.close();
}
