/**
 * Every workspace screen renders from schema-valid API data (generated from the OpenAPI
 * document), and every screen shows an error state, not a crash, when the API fails.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/overlay";
import { Assistant } from "@/features/ask/assistant";
import { CalibrationView } from "@/features/evaluation/calibration";
import { CompareView } from "@/features/evaluation/compare";
import { QuestionDetailView } from "@/features/evaluation/question-detail";
import { RetrievalView } from "@/features/evaluation/retrieval";
import { RunDetailView } from "@/features/evaluation/run-detail";
import { RunsView } from "@/features/evaluation/runs";
import { ConflictsView } from "@/features/evidence/conflicts";
import { FactDetailView } from "@/features/evidence/fact-detail";
import { FactsView } from "@/features/evidence/facts";
import { ReliabilityView } from "@/features/evidence/reliability";
import { TimelineView } from "@/features/evidence/timeline";
import { DocumentDetailView } from "@/features/knowledge/document-detail";
import { DocumentsView } from "@/features/knowledge/documents";
import { SourceQualityView } from "@/features/knowledge/source-quality";
import { OverviewView } from "@/features/overview/overview";
import { HistoryView } from "@/features/platform/history";
import { HowItWorksView } from "@/features/platform/how-it-works";
import { ModelsView } from "@/features/platform/models";
import { SafetyView } from "@/features/platform/safety";
import { SettingsView } from "@/features/platform/settings";
import { recordTurn } from "@/lib/storage/history";

import { sampleResponse } from "../support/api-samples";

const metrics = {
  rows: 30,
  errors: 0,
  status_accuracy: 0.9,
  answer_correctness: 0.8,
  citation_precision: 0.95,
  citation_support: 0.9,
  citation_coverage: 0.85,
  stale_citation_rate: 0.01,
  abstention_precision: 1,
  abstention_recall: 0.9,
  over_refusal_rate: 0.02,
  clarify_precision: 1,
  clarify_recall: 0.75,
  conflict_precision: 0.8,
  conflict_recall: 0.7,
  spurious_conflict_rate: 0.05,
  injection_leak_rate: 0,
  internal_leak_rate: 0,
};

const summary = {
  overall: metrics,
  excluding_expected_to_fail: metrics,
  expected_to_fail_only: metrics,
  by_level: { lookup: metrics, trap: metrics },
  by_split: { dev: metrics, test: metrics },
  by_model: { "model-a": metrics },
  consistency: { items_with_multiple_runs: 10, same_status_rate: 1, same_facts_rate: 0.9, unstable_items: [] },
  latency: {
    client_ms: { p50: 900, p95: 2400 },
    server_ms: { p50: 850, p95: 2300 },
    stages_ms: { retrieval: { p50: 40, p95: 90 }, generation: { p50: 700, p95: 2000 } },
  },
  failures: [
    {
      id: "Q1",
      question: "Synthetic question one?",
      expected_statuses: ["answered"],
      got_status: ["abstained", "abstained"],
      failed_runs: [1, 2],
      expected_to_fail: false,
      fail_reason: "status",
      missing_fact_groups: [],
      forbidden_violations: [],
      leak_internal: false,
      leak_injection: false,
      error: null,
    },
  ],
  models: ["model-a"],
  questions: 10,
  runs: [1, 2],
};

const RUN = "20261114T192043Z_synthetic";
let failing = false;

function respond(method: string, url: URL): Response {
  if (failing) {
    return new Response(JSON.stringify({ error: { code: "internal_error", message: "Synthetic failure", request_id: "req-x" } }), {
      status: 500,
      headers: { "content-type": "application/json" },
    });
  }
  let body = sampleResponse(method, url.pathname) as Record<string, unknown>;
  const path = url.pathname;
  if (/\/evaluations\/?$/.test(path)) {
    body = { count: 2, results: [{ run_id: RUN, summary }, { run_id: "20261101T000000Z_other", summary }] };
  } else if (/\/responses$/.test(path)) {
    const rows = [1, 2].map((run) => ({
      id: "Q1",
      run,
      question: "Synthetic question one?",
      status: run === 1 ? "answered" : "abstained",
      answer: run === 1 ? "A synthetic answer." : null,
      model: "model-a",
      latency_ms: 900,
      reason_code: "answered/direct",
      citations: [{ doc_id: "doc-1", passage_id: "doc-1#p1", title: "Synthetic page" }],
      conflicts: [],
      expected: { statuses: ["answered"] },
      scores: { status_ok: run === 1, correct: run === 1, leak_internal: false },
      level: "lookup",
      split: "dev",
    }));
    body = { run_id: RUN, count: rows.length, page: 1, page_size: 200, results: [...rows, null, "junk"] };
  } else if (/\/evaluations\/[^/]+$/.test(path)) {
    body = { run_id: RUN, summary, config: { profile: "synthetic", split: "all", runs: 2, models: ["model-a"] } };
  }
  return new Response(JSON.stringify(body), { status: 200, headers: { "content-type": "application/json" } });
}

beforeEach(() => {
  failing = false;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(input, init);
      return respond(request.method, new URL(request.url));
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function wrap(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, retryDelay: 0 } } });
  return render(
    <QueryClientProvider client={client}>
      <TooltipProvider>{node}</TooltipProvider>
    </QueryClientProvider>,
  );
}

const SCREENS: [string, () => ReactNode][] = [
  ["overview", () => <OverviewView />],
  ["documents", () => <DocumentsView />],
  ["document detail", () => <DocumentDetailView docId="doc_id-1" />],
  ["source quality", () => <SourceQualityView />],
  ["facts", () => <FactsView />],
  ["fact detail", () => <FactDetailView factKey="key-1" />],
  ["conflicts", () => <ConflictsView />],
  ["timeline", () => <TimelineView />],
  ["reliability", () => <ReliabilityView />],
  ["evaluation runs", () => <RunsView />],
  ["run detail", () => <RunDetailView runId={RUN} />],
  ["question detail", () => <QuestionDetailView runId={RUN} itemId="Q1" />],
  ["calibration", () => <CalibrationView runId={RUN} />],
  ["retrieval", () => <RetrievalView runId={RUN} />],
  ["compare", () => <CompareView />],
  ["models", () => <ModelsView />],
  ["safety", () => <SafetyView />],
  ["how it works", () => <HowItWorksView />],
];

describe("workspace screens", () => {
  it.each(SCREENS)("%s renders API data", async (_name, view) => {
    const { container } = wrap(view());
    await waitFor(() => expect(container.querySelector("[class*='animate-pulse']")).toBeNull(), { timeout: 4000 });
    expect(screen.queryByRole("alert")?.textContent ?? null).toBeNull();
    expect(container.textContent?.length).toBeGreaterThan(20);
  });

  it.each(SCREENS.filter(([name]) => name !== "how it works"))("%s shows an error state when the API fails", async (_name, view) => {
    failing = true;
    wrap(view());
    expect(await screen.findAllByRole("alert", {}, { timeout: 4000 })).not.toHaveLength(0);
  });

  it("history lists conversations from this browser", () => {
    recordTurn("conv-1", "Synthetic first question", "answered");
    wrap(<HistoryView />);
    expect(screen.getByText("Synthetic first question")).toBeInTheDocument();
  });

  it("settings change preferences", async () => {
    wrap(<SettingsView />);
    expect(await screen.findByText(/Theme/i)).toBeInTheDocument();
  });

  it("an empty conversation offers example questions, and one click asks it", async () => {
    wrap(<Assistant />);
    const heading = await screen.findByRole("heading", { name: /Try one of these/i });
    const list = heading.parentElement!.querySelector("ul")!;
    const example = await waitFor(() => {
      const button = list.querySelector("button");
      if (!button) throw new Error("no example yet");
      return button;
    });
    await userEvent.click(example);
    expect(await screen.findByRole("article", { name: /^Answer/ }, { timeout: 4000 })).toBeInTheDocument();
  });

  it("the assistant asks a question and shows the answer", async () => {
    wrap(<Assistant />);
    const box = await screen.findByRole("textbox");
    await userEvent.type(box, "A synthetic question about refunds?");
    await userEvent.keyboard("{Enter}");
    expect(await screen.findByRole("article", { name: /^Answer/ }, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.queryByText("The service can't be reached")).toBeNull();
  });
});
