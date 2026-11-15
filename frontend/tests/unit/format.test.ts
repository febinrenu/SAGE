import { describe, expect, it } from "vitest";

import {
  date,
  describeReason,
  factStatus,
  humanFact,
  humanize,
  ms,
  number,
  outcomeHelp,
  percent,
  runLabel,
  sentenceCase,
} from "@/lib/format";
import { headlineRun, latestRun, METRICS } from "@/lib/evaluation";
import { cn } from "@/lib/cn";

describe("format", () => {
  it("humanizes enum values without inventing meaning", () => {
    expect(humanize("resolved_by_changelog")).toBe("resolved by changelog");
    expect(humanize("answered/direct")).toBe("answered / direct");
    expect(humanize(null)).toBe("");
    expect(sentenceCase("single_source")).toBe("Single source");
    expect(sentenceCase("")).toBe("");
  });

  it("describes known reason codes and passes unknown ones through", () => {
    expect(describeReason("abstained/out_of_scope")).toMatch(/does not cover/);
    expect(describeReason("something/new")).toBe("something/new");
    expect(outcomeHelp("clarify")).toMatch(/depends/);
    expect(outcomeHelp("unknown")).toBe("");
  });

  it("labels fact statuses, keeping unknown statuses readable", () => {
    expect(factStatus("unresolved").label).toBe("Unresolved");
    expect(factStatus("brand_new_status")).toEqual({ label: "brand new status", note: "" });
  });

  it("shows a fact with its conditions", () => {
    expect(humanFact({ subject: "plan", attribute: "fee", qualifiers: [["plan", "Pro"]] })).toBe("plan · fee (Pro)");
    expect(humanFact({ subject: "plan", attribute: "fee", qualifiers: "bad" })).toBe("plan · fee");
  });

  it("formats numbers, durations and percentages, with a dash for missing values", () => {
    expect(percent(0.958)).toBe("95.8%");
    expect(percent(null)).toBe("–");
    expect(percent(Number.NaN)).toBe("–");
    expect(ms(840)).toBe("840 ms");
    expect(ms(1530)).toBe("1.5 s");
    expect(ms(12_400)).toBe("12 s");
    expect(ms(undefined)).toBe("–");
    expect(number(12345)).toBe("12,345");
    expect(number(null)).toBe("–");
  });

  it("formats dates and says when a page is undated", () => {
    expect(date("2025-04-08")).toBe("8 Apr 2025");
    expect(date(null)).toBe("Undated");
    expect(date("not a date")).toBe("not a date");
  });

  it("reads run ids", () => {
    expect(runLabel("20261114T192043Z_extractive")).toEqual({ when: "14 Nov, 19:20 UTC", profile: "extractive" });
    expect(runLabel("_scratch")).toEqual({ when: "_scratch", profile: "" });
  });

  it("picks the latest run by its timestamp", () => {
    expect(latestRun([{ run_id: "20261101T000000Z_a" }, { run_id: "20261114T000000Z_b" }])?.run_id).toBe("20261114T000000Z_b");
    expect(latestRun([])).toBeUndefined();
    const runs = [{ run_id: "20261115T110000Z_groq" }, { run_id: "20261115T120000Z_local" }, { run_id: "20261101T000000Z_groq" }];
    expect(headlineRun(runs, "groq")?.run_id).toBe("20261115T110000Z_groq");
    expect(headlineRun(runs, "extractive")?.run_id).toBe("20261115T120000Z_local");
    expect(headlineRun(runs, null)?.run_id).toBe("20261115T120000Z_local");
    // A comparison run with part of the system switched off is never the headline.
    const withAblation = [...runs, { run_id: "20261115T160000Z_groq_no-evidence-graph", ablation: "no-evidence-graph" }];
    expect(latestRun(withAblation)?.run_id).toBe("20261115T120000Z_local");
    expect(headlineRun(withAblation, "groq")?.run_id).toBe("20261115T110000Z_groq");
  });

  it("defines every metric shown on the evaluation pages", () => {
    const keys = METRICS.map((m) => m.key);
    expect(new Set(keys).size).toBe(keys.length);
    for (const metric of METRICS) expect(metric.definition.length).toBeGreaterThan(10);
  });

  it("joins class names, skipping falsy parts", () => {
    expect(cn("a", false, null, undefined, "b")).toBe("a b");
  });
});
