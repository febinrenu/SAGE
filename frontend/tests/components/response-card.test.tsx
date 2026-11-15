import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/overlay";
import { ResponseCard } from "@/features/ask/response-card";
import { askResponseSchema, type ValidatedAskResponse } from "@/lib/api/ask-schema";

import { answered } from "../unit/api.test";

function renderCard(overrides: Partial<ValidatedAskResponse> = {}, handlers = { onOpenPassage: vi.fn(), onChoose: vi.fn() }) {
  const response = askResponseSchema.parse({ ...answered, ...overrides });
  render(
    <TooltipProvider>
      <ResponseCard question="How long are refunds?" response={response} showDetails={false} choosing={false} {...handlers} />
    </TooltipProvider>,
  );
  return handlers;
}

describe("ResponseCard", () => {
  it("shows an answered response with numbered inline citations that open the passage", async () => {
    const { onOpenPassage } = renderCard();
    const card = screen.getByRole("article", { name: "Answer: answered" });
    expect(within(card).getByText("Answered from the evidence")).toBeInTheDocument();
    expect(within(card).getByText(/Refunds are available for 30 days/)).toBeInTheDocument();
    await userEvent.click(within(card).getByRole("button", { name: "Source 1: Refunds" }));
    expect(onOpenPassage).toHaveBeenCalledWith({ docId: "doc-a", passageId: "doc-a#p2", title: "Refunds" });
    expect(within(card).getByText(/uncalibrated/)).toBeInTheDocument();
  });

  it("offers clarification options that continue the conversation", async () => {
    const { onChoose } = renderCard({
      status: "clarify",
      answer: null,
      answer_segments: null,
      citations: [],
      reason_code: "clarify/unbound_qualifier",
      clarification: { question: "Which plan?", dimension: "plan", options: ["Starter", "Pro"] },
    });
    await userEvent.click(screen.getByRole("button", { name: "Pro" }));
    expect(onChoose).toHaveBeenCalledWith("Pro");
  });

  it("shows an abstention without an answer or sources", () => {
    renderCard({ status: "abstained", answer: null, answer_segments: null, citations: [], reason_code: "abstained/out_of_scope" });
    expect(screen.getByRole("article", { name: "Answer: abstained" })).toBeInTheDocument();
    expect(screen.getByText("The documentation does not cover this topic")).toBeInTheDocument();
    expect(screen.queryByText(/^Source/)).not.toBeInTheDocument();
  });

  it("shows disagreements and warnings", () => {
    renderCard({
      conflicts: [
        {
          doc_ids: ["doc-a", "doc-b"],
          resolution: "Pages disagree on the window; neither is dated.",
          fact_key: "refund:window",
          values: [
            { value: "30 days", doc_ids: ["doc-a"] },
            { value: "14 days", doc_ids: ["doc-b"] },
          ],
          status: "unresolved",
          basis: "unresolved",
        },
      ],
      warnings: ["One source is undated."],
    });
    expect(screen.getByText("Pages disagree on the window; neither is dated.")).toBeInTheDocument();
    expect(screen.getByText("One source is undated.")).toBeInTheDocument();
  });

  it("reveals the reasoning and the rule that decided", async () => {
    renderCard();
    await userEvent.click(screen.getByRole("button", { name: /Why this answer/ }));
    expect(screen.getByText("One current source states the window.")).toBeInTheDocument();
    expect(screen.getAllByText("answered/direct").length).toBeGreaterThan(0);
  });
});
