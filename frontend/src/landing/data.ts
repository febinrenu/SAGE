import "server-only";

import { cacheLife } from "next/cache";

import { orNull, serverApi } from "@/lib/api/server";
import { asSummary, latestRun } from "@/lib/evaluation";

/**
 * Real numbers for the landing page, read from the API when the page is built or revalidated.
 * When the API cannot be reached, every field is null and the page prints no numbers at all.
 */
import type { LandingData } from "./types";

export type { LandingData };

interface EvaluationRow {
  question?: string;
  answer?: string | null;
  status?: string;
  answer_segments?: { text: string; citation_indices: number[] }[] | null;
  citations?: { title?: string; passage?: string; passage_id?: string; doc_type?: string; date?: string | null }[];
  scores?: { correct?: boolean };
}

async function loadExample(runId: string | undefined): Promise<LandingData["example"]> {
  // One real answer, taken from the latest published evaluation run: answered, scored correct,
  // resting on at least two passages and stating a figure. Nothing about it is written here.
  if (!runId) return null;
  const data = await orNull(
    serverApi(6000).GET("/api/v1/evaluations/{run_id}/responses", {
      params: { path: { run_id: runId }, query: { status: "answered", page_size: 200 } },
    }),
  );
  const rows = (data?.results ?? []) as EvaluationRow[];
  const pick = rows.find(
    (row) =>
      row.scores?.correct === true &&
      // A standalone question (not a follow-up that relies on an earlier turn).
      typeof row.question === "string" &&
      row.question.trim().endsWith("?") &&
      (row.citations?.length ?? 0) >= 2 &&
      typeof row.answer === "string" &&
      row.answer.length >= 50 &&
      row.answer.length <= 420 &&
      /\d/.test(row.answer) &&
      (row.citations ?? []).every((c) => (c.passage?.length ?? 0) > 40),
  );
  if (!pick || !pick.question || !pick.answer) return null;
  return {
    question: pick.question,
    answer: pick.answer,
    segments: pick.answer_segments ?? null,
    citations: (pick.citations ?? []).slice(0, 3).map((c) => ({
      title: c.title ?? "",
      passage: c.passage ?? "",
      passage_id: c.passage_id ?? "",
      doc_type: c.doc_type ?? "",
      date: c.date ?? null,
    })),
  };
}

export async function loadLandingData(): Promise<LandingData> {
  "use cache";
  cacheLife("minutes");

  const api = serverApi();
  const [overview, evaluations, documents] = await Promise.all([
    orNull(api.GET("/api/v1/overview")),
    orNull(api.GET("/api/v1/evaluations")),
    orNull(api.GET("/api/v1/documents")),
  ]);

  const years = [
    ...new Set(
      (documents?.results ?? [])
        .map((d) => (d.stated_date ? Number(d.stated_date.slice(0, 4)) : null))
        .filter((y): y is number => y !== null),
    ),
  ].sort();
  const topics = (overview?.corpus.topics ?? []).map((t) => t.label);
  const run = latestRun(evaluations?.results ?? []);
  const summary = run ? asSummary(run.summary) : null;

  return {
    documents: overview?.corpus.documents ?? null,
    passages: overview?.corpus.passages ?? null,
    claims: overview?.evidence?.claims ?? null,
    changeEvents: overview?.evidence?.change_events ?? null,
    conflictsResolved: overview?.evidence?.conflicts.resolved ?? null,
    conflictsOpen: overview?.evidence?.conflicts.unresolved ?? null,
    quarantined: overview?.corpus.quarantined_spans ?? null,
    years,
    topics,
    evaluation:
      run && summary
        ? {
            runId: run.run_id,
            questions: summary.questions ?? null,
            runs: summary.runs?.length ?? null,
            models: summary.models ?? [],
            statusAccuracy: summary.overall?.status_accuracy ?? null,
            answerCorrectness: summary.overall?.answer_correctness ?? null,
            overRefusal: summary.overall?.over_refusal_rate ?? null,
            consistency: summary.consistency?.same_status_rate ?? null,
            failures: summary.failures?.length ?? null,
            internalLeaks: summary.overall?.internal_leak_rate ?? null,
          }
        : null,
    example: await loadExample(run?.run_id),
  };
}
