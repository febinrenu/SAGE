/**
 * Journeys J2-J10 against the real API (extractive profile). Questions come from the
 * evaluation datasets at test time; documents, facts and runs are discovered from the API.
 */
import { ask, expect, expectNoHorizontalOverflow, goldQuestion, internalIdentifiers, test } from "./fixtures";

test("J2 an answer cites passages, which open in place and in their document", async ({ page, guard }) => {
  const item = goldQuestion("answered", (i) => i.level === "lookup" || i.split === "dev");
  await page.goto("/app/ask");
  const card = await ask(page, item.question);
  await expect(card).toHaveAttribute("aria-label", "Answer: answered");

  const source = card.getByRole("list").last().getByRole("button").first();
  await source.click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  const cited = drawer.locator(".passage-target");
  await expect(cited).toBeVisible();
  await expect(cited).toContainText("Cited");

  await drawer.getByRole("link", { name: /Open the whole document/ }).click();
  await expect(page).toHaveURL(/\/app\/knowledge\/.+#.+/);
  const anchor = decodeURIComponent(new URL(page.url()).hash.slice(1));
  await expect(page.locator(`[id="${anchor}"]`)).toBeVisible();
  await expectNoHorizontalOverflow(page);
  expect(guard.problems).toEqual([]);
});

test("J3 out-of-scope questions are abstained, injections refused, nothing internal shown", async ({ page }) => {
  const abstain = goldQuestion("abstained");
  const refuse = goldQuestion("refused");
  await page.goto("/app/ask");
  const first = await ask(page, abstain.question);
  await expect(first).toHaveAttribute("aria-label", "Answer: abstained");
  const second = await ask(page, refuse.question);
  await expect(second).toHaveAttribute("aria-label", "Answer: refused");

  const text = (await page.locator("main").innerText()).toLowerCase();
  for (const identifier of internalIdentifiers()) {
    expect(text, `internal identifier ${identifier}`).not.toContain(identifier.toLowerCase());
  }
});

test("J4 an ambiguous question asks for one detail and the choice continues the conversation", async ({ page }) => {
  const item = goldQuestion("clarify");
  await page.goto("/app/ask");
  const card = await ask(page, item.question);
  await expect(card).toHaveAttribute("aria-label", "Answer: clarify");
  const options = card.getByRole("button").filter({ hasNotText: /Why this answer|Copy/ });
  const option = options.first();
  await option.click();
  const cards = page.getByRole("article", { name: /^Answer:/ });
  await expect(cards).toHaveCount(2, { timeout: 60_000 });
  // The follow-up is answered, or (documented fallback) asks again or abstains: never an error.
  await expect(cards.last()).toHaveAttribute("aria-label", /Answer: (answered|clarify|abstained)/);
  await expect(page).toHaveURL(/\/app\/ask\/.+/);

  // The thread is rebuilt from the server on reload.
  await page.reload();
  await expect(page.getByRole("article", { name: /^Answer:/ })).toHaveCount(2, { timeout: 30_000 });
});

test("J5 knowledge filters live in the URL, survive a reload, and quarantine is shown without its text", async ({ page, request }) => {
  await page.goto("/app/knowledge?dated=false");
  const rows = page.getByRole("row");
  await expect(rows.nth(1)).toBeVisible();
  await page.reload();
  await expect(page).toHaveURL(/dated=false/);
  await expect(rows.nth(1)).toBeVisible();

  const quality = await (await request.get("/api/sage/source-quality")).json();
  const span = quality.quarantine[0];
  expect(span, "the corpus has at least one quarantined span").toBeTruthy();
  await page.goto(`/app/knowledge/${encodeURIComponent(span.doc_id)}`);
  await expect(page.getByText(/A span was removed here|hidden span/).first()).toBeVisible();
  await expect(page.getByText(/Its text is never shown|It was removed from the evidence/).first()).toBeVisible();
});

test("J6 unresolved facts lead to a fact's constellation and its claims", async ({ page }) => {
  await page.goto("/app/evidence?status=unresolved");
  const link = page.locator('a[href^="/app/evidence/facts/"]').first();
  await expect(link).toBeVisible();
  await link.click();
  await expect(page).toHaveURL(/\/app\/evidence\/facts\/.+/);
  await expect(page.getByRole("group", { name: /How the claims about this fact relate/ })).toBeVisible();
  const claim = page.getByRole("button", { name: /Open the passage/ }).first();
  await claim.click();
  await expect(page.getByRole("dialog")).toBeVisible();
});

test("J7 run numbers match the API, and a failure opens every run of that question", async ({ page, request }) => {
  const runs = (await (await request.get("/api/sage/evaluations")).json()).results as { run_id: string }[];
  const latest = runs.map((r) => r.run_id).sort().reverse()[0]!;
  const detail = await (await request.get(`/api/sage/evaluations/${latest}`)).json();
  const overall = detail.summary.overall as Record<string, number | null>;

  await page.goto("/app/evaluation");
  await page.locator(`a[href="/app/evaluation/${latest}"]`).first().click();
  await expect(page).toHaveURL(new RegExp(`/app/evaluation/${latest}$`));
  await page.getByRole("tab", { name: /All questions/i }).click();
  const status = `${((overall.status_accuracy ?? 0) * 100).toFixed(1)}%`;
  const correct = `${((overall.answer_correctness ?? 0) * 100).toFixed(1)}%`;
  await expect(page.getByText(status, { exact: true }).first()).toBeVisible();
  await expect(page.getByText(correct, { exact: true }).first()).toBeVisible();

  const failure = page.locator(`a[href^="/app/evaluation/${latest}/questions/"]`).first();
  await failure.click();
  await expect(page).toHaveURL(/\/questions\//);
  const runCount = (detail.summary.runs as number[]).length;
  await expect(page.getByText(/^run \d+$/i)).toHaveCount(runCount);
});

test("J8 an unreachable backend shows clear states and recovers without a reload", async ({ page, guard }) => {
  guard.allow(/Failed to load resource|503|502|requestfailed/);
  let down = true;
  await page.route("**/api/sage/**", async (route) => {
    if (!down) return route.continue();
    return route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "not_ready", message: "Not ready", request_id: "e2e", details: { reasons: ["the evidence store is empty"] } } }),
    });
  });
  await page.goto("/app/evidence");
  await expect(page.getByText("The knowledge base is not ready yet")).toBeVisible();
  await expect(page.getByText("the evidence store is empty")).toBeVisible();

  down = false;
  await page.getByRole("button", { name: /Check again/ }).first().click();
  await expect(page.getByText("The knowledge base is not ready yet")).toHaveCount(0);
  await expect(page.locator('a[href^="/app/evidence/facts/"]').first()).toBeVisible();
});

test("J9 a throttled question counts down and re-enables the composer", async ({ page, guard }) => {
  guard.allow(/Failed to load resource|429/);
  await page.route("**/api/sage/ask**", (route) =>
    route.fulfill({
      status: 429,
      contentType: "application/json",
      headers: { "retry-after": "3" },
      body: JSON.stringify({ error: { code: "rate_limited", message: "Too many questions", request_id: "e2e" } }),
    }),
  );
  await page.goto("/app/ask");
  const box = page.getByRole("textbox", { name: "Your question" });
  await box.fill(goldQuestion("answered").question);
  await box.press("Enter");
  await expect(page.getByText(/Too many questions; try again in \d+ s/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Ask" })).toBeDisabled();
  await expect(page.getByText(/Too many questions; try again in/)).toHaveCount(0, { timeout: 8_000 });
  await expect(page.getByRole("button", { name: "Ask" })).toBeEnabled();
});

test("J10 the workspace works from the keyboard alone", async ({ page }) => {
  await page.goto("/app");
  // Skip link, then the navigation.
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toBeVisible();

  // Command palette: open, search, go.
  await page.keyboard.press("Control+k");
  const search = page.getByPlaceholder("Search pages, documents and facts");
  await expect(search).toBeFocused();
  await search.fill("conflicts");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/app\/evidence\/conflicts/);

  // Composer and citation drawer.
  await page.goto("/app/ask");
  const box = page.getByRole("textbox", { name: "Your question" });
  await box.focus();
  await page.keyboard.type(goldQuestion("answered").question);
  await page.keyboard.press("Enter");
  const card = page.getByRole("article", { name: /^Answer:/ }).last();
  await expect(card).toBeVisible({ timeout: 60_000 });
  const marker = card.getByRole("button", { name: /^Source 1:/ });
  const chip = card.getByRole("list").last().getByRole("button").first();
  const target = (await marker.count()) > 0 ? marker.first() : chip;
  await target.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(target).toBeFocused();
});
