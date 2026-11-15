/**
 * Repository guards for the frontend:
 *  - the product name is spelled out only in src/config/brand.ts;
 *  - no knowledge-base content is hard-coded (file names, document titles, evaluation questions):
 *    everything shown about the corpus comes from the API at runtime;
 *  - server-only secrets are never read from client-reachable code.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";

import { describe, expect, it } from "vitest";

import { brand } from "@/config/brand";

const frontend = join(__dirname, "..", "..");
const repo = join(frontend, "..");
const src = join(frontend, "src");

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

const GENERATED = new Set(["lib/api/openapi.json", "lib/api/schema.d.ts"]);
const sources = walk(src)
  .map((path) => ({ path, rel: relative(src, path).split(sep).join("/") }))
  .filter(({ rel }) => /\.(tsx?|css|mjs)$/.test(rel) && !GENERATED.has(rel))
  .map(({ path, rel }) => ({ rel, text: readFileSync(path, "utf8") }));

describe("frontend guards", () => {
  it("spells the product name only in src/config/brand.ts", () => {
    const pattern = new RegExp(`\\b${brand.name}\\b`);
    const offenders = sources.filter(({ rel, text }) => rel !== "config/brand.ts" && pattern.test(text)).map((s) => s.rel);
    expect(offenders).toEqual([]);
  });

  it("hard-codes no knowledge-base file names or document titles", () => {
    const snapshot = JSON.parse(readFileSync(join(repo, "data", "derived", "kb_snapshot.json"), "utf8")) as {
      documents: { doc_id: string; title: string }[];
    };
    const needles = new Set<string>();
    for (const doc of snapshot.documents) {
      needles.add(doc.doc_id);
      needles.add(doc.doc_id.replace(/\.\w+$/, ""));
      // Short generic titles ("Pricing") would match ordinary words; long ones are distinctive.
      if (doc.title.split(/\s+/).length >= 4) needles.add(doc.title);
    }
    const offenders: string[] = [];
    for (const { rel, text } of sources) {
      for (const needle of needles) {
        if (needle.includes("-") || needle.includes(".") || needle.includes(" ")) {
          if (text.includes(needle)) offenders.push(`${rel}: ${needle}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("hard-codes no evaluation questions", () => {
    const questions = readdirSync(join(repo, "evaluation", "datasets"))
      .filter((name) => name.endsWith(".yaml"))
      .flatMap((name) =>
        [...readFileSync(join(repo, "evaluation", "datasets", name), "utf8").matchAll(/^\s*-?\s*question:\s*(.+)$/gm)].map(
          (m) => m[1]!.trim().replace(/^["']|["']$/g, ""),
        ),
      )
      .filter((q) => q.length > 20);
    expect(questions.length).toBeGreaterThan(20);
    const offenders = sources.flatMap(({ rel, text }) => questions.filter((q) => text.includes(q)).map((q) => `${rel}: ${q}`));
    expect(offenders).toEqual([]);
  });

  it("reads the API key only in server-only modules", () => {
    const readers = sources.filter(({ text }) => /SAGE_API_KEY|API_KEY\b/.test(text));
    for (const { rel, text } of readers) {
      expect(text, rel).toMatch(/import "server-only"/);
    }
    const publicEnv = sources.filter(({ text }) => /NEXT_PUBLIC_[A-Z_]*KEY/.test(text)).map((s) => s.rel);
    expect(publicEnv).toEqual([]);
  });

  it("keeps the 3D and scroll libraries out of the workspace", () => {
    const heavy = /from "(three|@react-three\/[\w-]+|gsap(\/\w+)?|lenis)"/;
    const offenders = sources.filter(({ rel, text }) => !rel.startsWith("landing/") && heavy.test(text)).map((s) => s.rel);
    expect(offenders).toEqual([]);
  });
});
