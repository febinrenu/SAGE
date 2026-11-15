import { z } from "zod";

// Never generate code at runtime: the Content Security Policy forbids eval, and zod would
// otherwise probe for it.
z.config({ jitless: true });

/**
 * The /ask response is the most important payload the UI shows, so it is validated at runtime
 * rather than only typed: a malformed answer is reported as an error, never half-rendered.
 * Unknown additive fields are allowed (the contract grows by addition only).
 */
const citation = z.object({
  doc_id: z.string(),
  passage: z.string(),
  passage_id: z.string(),
  title: z.string(),
  doc_type: z.string(),
  date: z.string().nullable(),
});

const conflict = z.object({
  doc_ids: z.array(z.string()),
  resolution: z.string(),
  fact_key: z.string(),
  values: z.array(z.object({ value: z.string(), doc_ids: z.array(z.string()) })),
  status: z.enum(["resolved", "unresolved"]),
  basis: z.string(),
});

export const askResponseSchema = z.looseObject({
  answer: z.string().nullable(),
  status: z.enum(["answered", "abstained", "clarify", "refused"]),
  citations: z.array(citation),
  conflicts: z.array(conflict),
  reasoning_summary: z.string(),
  model: z.string(),
  latency_ms: z.number().int().nonnegative(),
  request_id: z.string(),
  conversation_id: z.string().nullable(),
  reason_code: z.string(),
  clarification: z
    .object({ question: z.string(), dimension: z.string(), options: z.array(z.string()) })
    .nullable(),
  confidence: z
    .object({
      score: z.number(),
      label: z.enum(["high", "medium", "low"]),
      calibrated: z.boolean(),
      factors: z.record(z.string(), z.number()),
    })
    .nullable(),
  timings_ms: z.object({
    guard: z.number(),
    analysis: z.number(),
    retrieval: z.number(),
    decision: z.number(),
    generation: z.number(),
    validation: z.number(),
  }),
  warnings: z.array(z.string()),
  answer_segments: z
    .array(z.object({ text: z.string(), citation_indices: z.array(z.number().int().nonnegative()) }))
    .nullable()
    .optional(),
});

export type ValidatedAskResponse = z.infer<typeof askResponseSchema>;
