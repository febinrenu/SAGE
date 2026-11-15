/** J1: the landing page, chapter by chapter, and the way into the workspace. */
import { expect, expectNoHorizontalOverflow, test } from "./fixtures";

const CHAPTERS = ["arrival", "problem", "time", "conflict", "retrieval", "decision", "citations", "try", "measured", "close"];

test("J1 every chapter is reachable and the page hands over to the workspace", async ({ page, guard }, testInfo) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  for (const id of CHAPTERS) {
    await expect(page.locator(`#${id}`)).toHaveCount(1);
  }

  // Keyboard scrolling and wheel scrolling move through the chapters.
  await page.keyboard.press("PageDown");
  await page.mouse.wheel(0, 1600);

  const desktop = (page.viewportSize()?.width ?? 0) >= 1024;
  if (desktop) {
    // The chapter index links to every chapter and follows the reader.
    const rail = page.getByRole("navigation", { name: "Chapters" });
    await rail.getByRole("link").nth(5).click();
    await expect(page.locator("#decision")).toBeInViewport({ ratio: 0.3 });
    await expect(rail.locator('[aria-current="true"]')).toHaveCount(1);
  }

  // Pause motion stops the scene and is remembered.
  const pause = page.getByRole("button", { name: /Pause motion|Resume motion|Play motion/ });
  if (testInfo.project.name !== "reduced-motion") {
    await pause.click();
    await expect(pause).toHaveAttribute("aria-pressed", "true");
    await page.reload();
    await expect(page.getByRole("button", { name: /motion/i }).first()).toHaveAttribute("aria-pressed", "true");
  }

  // The measured chapter shows the latest evaluation's numbers.
  await page.locator("#measured").scrollIntoViewIfNeeded();
  await expect(page.locator("#measured").getByText(/%/).first()).toBeVisible();

  await page.locator("#close").scrollIntoViewIfNeeded();
  await page.locator("#close").getByRole("link", { name: /Open the workspace/ }).click();
  await expect(page).toHaveURL(/\/app$/);
  expect(guard.problems).toEqual([]);
});

test("J1 the live demo answers through the proxy", async ({ page }) => {
  await page.goto("/#try");
  const box = page.locator("#try").getByRole("textbox");
  await expect(box).toBeVisible();
  const chip = page.locator("#try").getByRole("button").filter({ hasNotText: /^$/ }).nth(1);
  if (await chip.count()) {
    await chip.click();
  }
  await expect(page.locator("#try").getByText(/Answered|Not in the documentation|Needs one detail|Declined/).first()).toBeVisible({
    timeout: 60_000,
  });
});
