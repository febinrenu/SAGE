/**
 * Shared fixtures for every browser journey:
 *  - a console guard: console errors, page errors, failed requests and hydration warnings fail
 *    the test (benign GPU driver chatter from software WebGL is ignored);
 *  - an overflow check: the page never scrolls sideways;
 *  - gold questions and internal identifiers read from the repository at test time, so no
 *    question text or corpus content is copied into the web app.
 */
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

import { test as base, expect, type Page } from "@playwright/test";
import { parse } from "yaml";

const repo = join(__dirname, "..", "..", "..");

export interface GoldItem {
  id: string;
  question: string;
  split?: string;
  level?: string;
  expected_status?: string;
  expected_status_any?: string[];
}

export function goldItems(): GoldItem[] {
  const dir = join(repo, "evaluation", "datasets");
  return readdirSync(dir)
    .filter((name) => name.endsWith(".yaml"))
    .flatMap((name) => (parse(readFileSync(join(dir, name), "utf8")) as GoldItem[] | null) ?? [])
    .filter((item) => item && typeof item.question === "string");
}

export function goldQuestion(status: string, predicate: (item: GoldItem) => boolean = () => true): GoldItem {
  const item = goldItems().find(
    (i) => (i.expected_status === status || (i.expected_status_any?.length === 1 && i.expected_status_any[0] === status)) && predicate(i),
  );
  if (!item) throw new Error(`No gold question expects ${status}`);
  return item;
}

/** Identifiers of documents that are not published for customers (never to appear in the UI). */
export function internalIdentifiers(): string[] {
  const snapshot = JSON.parse(readFileSync(join(repo, "data", "derived", "kb_snapshot.json"), "utf8")) as {
    documents: { doc_id: string; title: string; audience: string }[];
  };
  return snapshot.documents
    .filter((doc) => doc.audience !== "public")
    .flatMap((doc) => [doc.doc_id, doc.title])
    .filter((value) => value.length > 6);
}

const BENIGN = [/GL Driver Message/i, /GPU stall/i, /THREE\.Clock/i, /WebGL/i, /Download the React DevTools/i];

export interface Guard {
  problems: string[];
  allow: (pattern: RegExp) => void;
}

export const test = base.extend<{ guard: Guard }>({
  guard: async ({ page }, use, testInfo) => {
    const problems: string[] = [];
    const allowed: RegExp[] = [...BENIGN];
    const ok = (text: string) => allowed.some((pattern) => pattern.test(text));
    page.on("console", (message) => {
      const text = message.text();
      // A failed load is reported with its address by the response listener below.
      if (/^Failed to load resource/.test(text)) return;
      if (message.type() === "error" && !ok(text)) problems.push(`console.error: ${text}`);
      if (/hydrat/i.test(text) && !ok(text)) problems.push(`hydration: ${text}`);
    });
    page.on("pageerror", (error) => {
      if (!ok(String(error))) problems.push(`pageerror: ${error.message}`);
    });
    page.on("response", (response) => {
      if (response.status() !== 404) return;
      const text = `404 ${response.request().method()} ${response.url()}`;
      if (!ok(text)) problems.push(text);
    });
    page.on("requestfailed", (request) => {
      const failure = request.failure()?.errorText ?? "";
      // Navigation and cancelled fetches abort requests on purpose.
      if (/ERR_ABORTED|NS_BINDING_ABORTED|cancelled/i.test(failure)) return;
      const text = `${request.method()} ${request.url()} ${failure}`;
      if (!ok(text)) problems.push(`requestfailed: ${text}`);
    });
    await use({ problems, allow: (pattern) => allowed.push(pattern) });
    if (testInfo.status === testInfo.expectedStatus) {
      expect(problems, "console guard").toEqual([]);
    }
  },
});

export { expect };

export async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    width: window.innerWidth,
  }));
  expect(overflow.scroll, "horizontal overflow").toBeLessThanOrEqual(overflow.width);
}

/** Ask a question in the assistant and wait for its answer card. */
export async function ask(page: Page, question: string) {
  const box = page.getByRole("textbox", { name: "Your question" });
  await box.fill(question);
  await box.press("Enter");
  const cards = page.getByRole("article", { name: /^Answer:/ });
  await expect(cards.last()).toBeVisible({ timeout: 60_000 });
  return cards.last();
}
