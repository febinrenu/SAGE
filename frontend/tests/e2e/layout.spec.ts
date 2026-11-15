/**
 * Every route at every viewport: renders, never scrolls sideways, logs no errors, and has no
 * serious or critical accessibility violations. Dynamic routes use the first document, fact
 * and run the API returns.
 */
import AxeBuilder from "@axe-core/playwright";
import type { APIRequestContext } from "@playwright/test";

import { expect, expectNoHorizontalOverflow, test } from "./fixtures";

async function routes(request: APIRequestContext): Promise<string[]> {
  const json = async (path: string) => (await request.get(path)).json();
  const documents = await json("/api/sage/documents?page_size=1");
  const facts = await json("/api/sage/facts");
  const runs = await json("/api/sage/evaluations");
  const run = (runs.results as { run_id: string; summary: { failures?: { id: string }[] } }[])
    .map((r) => r)
    .sort((a, b) => b.run_id.localeCompare(a.run_id))[0];
  const encode = encodeURIComponent;
  return [
    "/",
    "/app",
    "/app/ask",
    "/app/knowledge",
    `/app/knowledge/${encode(documents.results[0].doc_id)}`,
    "/app/knowledge/quality",
    "/app/evidence",
    `/app/evidence/facts/${encode(facts.results[0].fact_key)}`,
    "/app/evidence/conflicts",
    "/app/evidence/timeline",
    "/app/evidence/reliability",
    "/app/evaluation",
    ...(run
      ? [
          `/app/evaluation/${run.run_id}`,
          `/app/evaluation/${run.run_id}/calibration`,
          `/app/evaluation/${run.run_id}/retrieval`,
          ...(run.summary.failures?.length ? [`/app/evaluation/${run.run_id}/questions/${encode(run.summary.failures[0]!.id)}`] : []),
        ]
      : []),
    "/app/evaluation/compare",
    "/app/models",
    "/app/safety",
    "/app/how-it-works",
    "/app/history",
    "/app/settings",
  ];
}

test("every route renders cleanly at this viewport", async ({ page, request, guard }) => {
  test.setTimeout(300_000);
  for (const path of await routes(request)) {
    await test.step(path, async () => {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      await expect(page.locator("main").first()).toBeVisible();
      await expect(page.locator("[class*='animate-pulse']")).toHaveCount(0, { timeout: 20_000 });
      await expectNoHorizontalOverflow(page);
      const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
      const serious = results.violations
        .filter((v) => v.impact === "serious" || v.impact === "critical")
        .map((v) => `${v.id}: ${v.nodes.length} (${v.nodes[0]?.target.join(" ")})`);
      expect(serious, `${path} accessibility`).toEqual([]);
    });
  }
  expect(guard.problems).toEqual([]);
});

test("unknown pages get the designed not-found page", async ({ page, guard }) => {
  guard.allow(/404 GET .*\/no-such-page/);
  const response = await page.goto("/no-such-page");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "No evidence for this page." })).toBeVisible();
});
