import { describe, expect, it } from "vitest";

import { askResponseSchema } from "@/lib/api/ask-schema";
import { ApiError, fromEnvelope, offlineError, toApiError } from "@/lib/api/errors";
import { answerAsMarkdown } from "@/features/ask/markdown";

export const answered = {
  answer: "Refunds are available for 30 days.",
  status: "answered",
  citations: [
    {
      doc_id: "doc-a",
      passage: "Card payments can be refunded within 30 days.",
      passage_id: "doc-a#p2",
      title: "Refunds",
      doc_type: "reference_article",
      date: "2025-03-01",
    },
  ],
  conflicts: [],
  reasoning_summary: "One current source states the window.",
  model: "extractive",
  latency_ms: 120,
  request_id: "req-1",
  conversation_id: "conv-1",
  reason_code: "answered/direct",
  clarification: null,
  confidence: { score: 0.8, label: "high", calibrated: false, factors: { support: 1 } },
  timings_ms: { guard: 1, analysis: 2, retrieval: 30, decision: 3, generation: 80, validation: 4 },
  warnings: [],
  answer_segments: [{ text: "Refunds are available for 30 days.", citation_indices: [0] }],
};

describe("/ask response validation", () => {
  it("accepts a well-formed response and keeps additive fields", () => {
    const parsed = askResponseSchema.parse({ ...answered, trace: { packs: [] } });
    expect(parsed.status).toBe("answered");
    expect((parsed as Record<string, unknown>).trace).toEqual({ packs: [] });
  });

  it("rejects an unknown status and a negative latency", () => {
    expect(askResponseSchema.safeParse({ ...answered, status: "maybe" }).success).toBe(false);
    expect(askResponseSchema.safeParse({ ...answered, latency_ms: -1 }).success).toBe(false);
  });

  it("allows responses without answer segments", () => {
    const { answer_segments: _unused, ...rest } = answered;
    expect(askResponseSchema.safeParse(rest).success).toBe(true);
  });
});

describe("API errors", () => {
  it("reads the backend error envelope", async () => {
    const response = new Response(
      JSON.stringify({ error: { code: "not_ready", message: "Warming up", request_id: "r-9", details: { reasons: ["no facts"] } } }),
      { status: 503, headers: { "retry-after": "5" } },
    );
    const error = await toApiError(response);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toBe("not_ready");
    expect(error.requestId).toBe("r-9");
    expect(error.reasons).toEqual(["no facts"]);
    expect(error.retryAfter).toBe(5);
    expect(error.isNotReady).toBe(true);
  });

  it("falls back to the status and the request id header", async () => {
    const error = await toApiError(new Response("<html>", { status: 429, headers: { "x-request-id": "r-2" } }));
    expect(error.code).toBe("http_429");
    expect(error.requestId).toBe("r-2");
    expect(error.isRateLimited).toBe(true);
    expect(error.reasons).toEqual([]);
    expect(fromEnvelope(new Response(null, { status: 404 }), null).isNotFound).toBe(true);
  });

  it("describes a transport failure as offline", () => {
    const error = offlineError();
    expect(error.isOffline).toBe(true);
    expect(error.status).toBe(0);
  });
});

describe("copy as Markdown", () => {
  it("numbers citations inline and lists the passages", () => {
    const text = answerAsMarkdown("How long are refunds?", askResponseSchema.parse(answered));
    expect(text).toContain("**Q:** How long are refunds?");
    expect(text).toContain("Refunds are available for 30 days.[1]");
    expect(text).toContain('1. Refunds (doc-a#p2): "Card payments can be refunded within 30 days."');
    expect(text).toContain("_answered, extractive, 120 ms_");
  });

  it("uses the plain answer and lists disagreements when there are no segments", () => {
    const text = answerAsMarkdown(
      "Q",
      askResponseSchema.parse({
        ...answered,
        answer_segments: null,
        conflicts: [
          { doc_ids: ["a", "b"], resolution: "The newer page wins.", fact_key: "k", values: [], status: "resolved", basis: "recency" },
        ],
      }),
    );
    expect(text).toContain("Refunds are available for 30 days.");
    expect(text).toContain("- The newer page wins.");
  });
});
