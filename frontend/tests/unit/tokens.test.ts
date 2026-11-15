import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { motion, palette } from "@/design/tokens";

const css = readFileSync(join(__dirname, "..", "..", "src", "styles", "tokens.css"), "utf8");

function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  expect(start, `${selector} block`).toBeGreaterThan(-1);
  const body = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((m) => [m[1]!, m[2]!.trim()]));
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

describe("design tokens", () => {
  it.each([
    ["light", ":root"],
    ["dark", ':root[data-theme="dark"]'],
  ] as const)("tokens.ts mirrors tokens.css for the %s theme", (theme, selector) => {
    const vars = block(selector);
    for (const [name, value] of Object.entries(palette[theme])) {
      expect(vars[name], `--${name}`).toBe(value);
    }
  });

  it("keeps motion durations identical", () => {
    const vars = block(":root");
    expect(vars["duration-fast"]).toBe(`${motion.fast}ms`);
    expect(vars["duration-base"]).toBe(`${motion.base}ms`);
    expect(vars["duration-slow"]).toBe(`${motion.slow}ms`);
  });

  it.each(["light", "dark"] as const)("body text meets WCAG AA on every %s surface", (theme) => {
    const p = palette[theme];
    for (const surface of [p.paper, p["paper-raised"], p["paper-sunken"]]) {
      expect(contrast(p.ink, surface)).toBeGreaterThanOrEqual(7);
      expect(contrast(p.graphite, surface)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("outcome markers keep readable text", () => {
    const p = palette.light;
    expect(contrast(p.ink, p.lime)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(p.ink, p.lavender)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(p.ink, p.aqua)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(p.paper, p.charcoal)).toBeGreaterThanOrEqual(4.5);
  });
});
