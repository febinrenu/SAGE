/**
 * The recorded demo replays what the API returned and invents nothing: filters and pages follow
 * the API's own rules, and an unrecorded question gets an honest error.
 */
import { describe, expect, it } from "vitest";

import { getKey, questionKey, replayFetch, type DemoAsk, type SnapshotStore } from "@/lib/demo/replay";

const docs = [
  { doc_id: "a.md", title: "Alpha guide", doc_type: "reference_article", is_dated: true, staleness: 0 },
  { doc_id: "b.txt", title: "Beta thread", doc_type: "forum_thread", is_dated: true, staleness: 1 },
  { doc_id: "c.md", title: "Gamma", doc_type: "reference_article", is_dated: false, staleness: 0 },
];
const rows = Array.from({ length: 5 }, (_, i) => ({
  id: `Q${i}`,
  run: 1,
  status: i % 2 ? "abstained" : "answered",
  level: "easy",
  split: i < 3 ? "dev" : "test",
  scores: { status_ok: i !== 4, correct: i !== 4 },
}));
const asks: Record<string, DemoAsk> = {
  [questionKey("How long do things take?")]: {
    response: { status: "clarify", answer: "Which plan?", conversation_id: "c-1" },
    branches: { [questionKey("Pro")]: { status: "answered", answer: "Two days.", conversation_id: "c-9" } },
  },
};

const recorded: Record<string, unknown> = {
  "/api/v1/documents": { count: 3, results: docs },
  "/api/v1/evaluations/r1/responses": { results: rows },
  "/api/v1/conflicts?status=resolved": { count: 0, results: [] },
  "/api/v1/activity?days=7": { days: 7 },
  "/api/v1/facts": { count: 0, results: [] },
};

const store: SnapshotStore = {
  get: async (key) => recorded[key],
  asks: async () => asks,
};
const api = replayFetch(store);
const get = async (path: string) => (await api(`http://demo${path}`)).json();
const ask = (body: object) =>
  api("http://demo/api/v1/ask", { method: "POST", body: JSON.stringify(body), headers: { "x-request-id": "r-1" } });

describe("recorded demo", () => {
  it("keys questions and queries loosely enough to match what a person types", () => {
    expect(questionKey("  How long   do things TAKE?? ")).toBe("how long do things take");
    expect(getKey("/x", new URLSearchParams("b=2&a=1&c="))).toBe("/x?a=1&b=2");
  });

  it("filters documents with the API's rules", async () => {
    expect((await get("/api/v1/documents?type=forum_thread")).count).toBe(1);
    expect((await get("/api/v1/documents?stale=false")).count).toBe(2);
    expect((await get("/api/v1/documents?dated=false&q=gam")).results[0].doc_id).toBe("c.md");
  });

  it("filters and pages a run's responses", async () => {
    const page = await get("/api/v1/evaluations/r1/responses?status=answered&page_size=2");
    expect(page.count).toBe(3);
    expect(page.results).toHaveLength(2);
    expect((await get("/api/v1/evaluations/r1/responses?failed=true")).results[0].id).toBe("Q4");
    expect((await get("/api/v1/evaluations/r1/responses?page=2&page_size=4")).results).toHaveLength(1);
  });

  it("replays exact recordings and the nearest activity window", async () => {
    expect(await get("/api/v1/facts/")).toEqual({ count: 0, results: [] });
    expect(await get("/api/v1/activity?days=5")).toEqual({ days: 7 });
    expect((await api("http://demo/api/v1/facts/unknown")).status).toBe(404);
  });

  it("answers a recorded question and its recorded follow-up in the same conversation", async () => {
    const first = await (await ask({ question: "how long do things take" })).json();
    expect(first.status).toBe("clarify");
    const reply = await (await ask({ question: "Pro", conversation_id: first.conversation_id })).json();
    expect(reply.answer).toBe("Two days.");
    expect(reply.conversation_id).toBe("c-1");
  });

  it("never invents an answer to a question that was not recorded", async () => {
    const response = await ask({ question: "Something nobody asked?" });
    expect(response.status).toBe(422);
    expect((await response.json()).error.code).toBe("demo_not_recorded");
  });
});
