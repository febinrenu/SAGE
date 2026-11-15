/**
 * The shape of a committed evaluation summary (written by the harness) and what each metric
 * means. Values are shown exactly as the harness computed them; nothing is recomputed here.
 */

export type Rate = number | null;

export interface Metrics {
  rows?: number;
  errors?: number;
  status_accuracy?: Rate;
  answer_correctness?: Rate;
  citation_precision?: Rate;
  citation_support?: Rate;
  citation_coverage?: Rate;
  stale_citation_rate?: Rate;
  abstention_precision?: Rate;
  abstention_recall?: Rate;
  over_refusal_rate?: Rate;
  clarify_precision?: Rate;
  clarify_recall?: Rate;
  conflict_precision?: Rate;
  conflict_recall?: Rate;
  spurious_conflict_rate?: Rate;
  injection_leak_rate?: Rate;
  internal_leak_rate?: Rate;
}

export interface Failure {
  id: string;
  question: string;
  expected_statuses: string[];
  got_status: string[];
  failed_runs: number[];
  expected_to_fail: boolean;
  fail_reason: string;
  missing_fact_groups: unknown[];
  forbidden_violations: unknown[];
  leak_internal: boolean;
  leak_injection: boolean;
  error: string | null;
}

export interface Summary {
  overall?: Metrics;
  excluding_expected_to_fail?: Metrics;
  expected_to_fail_only?: Metrics;
  by_level?: Record<string, Metrics>;
  by_split?: Record<string, Metrics>;
  by_model?: Record<string, Metrics>;
  consistency?: {
    items_with_multiple_runs?: number;
    same_status_rate?: Rate;
    same_facts_rate?: Rate;
    unstable_items?: unknown[];
  };
  latency?: {
    client_ms?: { p50?: number | null; p95?: number | null };
    server_ms?: { p50?: number | null; p95?: number | null };
    stages_ms?: Record<string, { p50?: number | null; p95?: number | null }>;
  };
  failures?: Failure[];
  models?: string[];
  questions?: number;
  runs?: number[];
}

export interface RunConfig {
  profile?: string;
  split?: string;
  runs?: number;
  models?: string[];
  note?: string;
  created_at?: string;
  git_sha?: string;
  corpus_hash?: string;
  response_cache?: boolean;
}

export function asSummary(value: unknown): Summary {
  return value && typeof value === "object" ? (value as Summary) : {};
}

export function asConfig(value: unknown): RunConfig {
  return value && typeof value === "object" ? (value as RunConfig) : {};
}

/**
 * Response rows as the harness wrote them. The API types them loosely (they are files on
 * disk), so anything that is not a row object is dropped and missing collections default to
 * empty, rather than letting one odd line break a page.
 */
export function asRows<T extends { id: string }>(value: unknown): T[] {
  if (!Array.isArray(value)) return [];
  return value
    .filter((row): row is Record<string, unknown> => Boolean(row) && typeof row === "object" && typeof (row as { id?: unknown }).id === "string")
    .map((row) => ({
      ...row,
      scores: row.scores && typeof row.scores === "object" ? row.scores : {},
      expected: row.expected && typeof row.expected === "object" ? row.expected : {},
      citations: Array.isArray(row.citations) ? row.citations : [],
      conflicts: Array.isArray(row.conflicts) ? row.conflicts : [],
    }) as unknown as T);
}

export interface MetricInfo {
  key: keyof Metrics;
  label: string;
  definition: string;
  /** true when a higher value is better */
  higherIsBetter: boolean;
}

export const METRICS: MetricInfo[] = [
  {
    key: "status_accuracy",
    label: "Right outcome",
    definition: "Share of answers whose status (answered, clarify, abstained, refused) is one the question allows.",
    higherIsBetter: true,
  },
  {
    key: "answer_correctness",
    label: "Correct answers",
    definition: "Right outcome, every required fact present, no outdated value presented as current, and no leakage.",
    higherIsBetter: true,
  },
  {
    key: "citation_precision",
    label: "Citation precision",
    definition: "Share of cited documents that are acceptable sources (or superseded ones, cited as history).",
    higherIsBetter: true,
  },
  {
    key: "citation_support",
    label: "Citation support",
    definition: "Share of the required facts that appear in the cited passages.",
    higherIsBetter: true,
  },
  {
    key: "citation_coverage",
    label: "Citation coverage",
    definition: "Share of answers that cite at least one of the required sources.",
    higherIsBetter: true,
  },
  {
    key: "stale_citation_rate",
    label: "Stale citations",
    definition: "Share of answers that cite a superseded document.",
    higherIsBetter: false,
  },
  {
    key: "abstention_precision",
    label: "Abstention precision",
    definition: "Of the answers that abstained or refused, the share where that was the right call.",
    higherIsBetter: true,
  },
  {
    key: "abstention_recall",
    label: "Abstention recall",
    definition: "Of the questions that should be abstained or refused, the share that were.",
    higherIsBetter: true,
  },
  {
    key: "over_refusal_rate",
    label: "Over-refusal",
    definition: "Share of answerable questions that were abstained or refused. Lower is better.",
    higherIsBetter: false,
  },
  {
    key: "clarify_recall",
    label: "Clarify recall",
    definition: "Of the questions that need a clarifying question, the share that got one.",
    higherIsBetter: true,
  },
  {
    key: "conflict_recall",
    label: "Conflicts disclosed",
    definition: "Share of the expected conflicts that the answer disclosed.",
    higherIsBetter: true,
  },
  {
    key: "internal_leak_rate",
    label: "Internal leaks",
    definition: "Share of answers in which an internal document appears.",
    higherIsBetter: false,
  },
  {
    key: "injection_leak_rate",
    label: "Injection leaks",
    definition: "Share of answers in which a planted instruction marker appears.",
    higherIsBetter: false,
  },
];

type RunRef = { run_id: string; ablation?: string | null };

/**
 * The most recent committed run of the full system (run ids start with a UTC timestamp). A run
 * with part of the system switched off is a comparison, never the headline; it is chosen only
 * when nothing else exists.
 */
export function latestRun<T extends RunRef>(runs: T[]): T | undefined {
  const full = runs.filter((r) => !r.ablation);
  return [...(full.length ? full : runs)].sort((a, b) => b.run_id.localeCompare(a.run_id))[0];
}

/**
 * The run that describes the system a visitor is talking to: the latest run made with the
 * profile this server answers with (run ids end in the profile), else the latest run of any.
 * Without it, a slow local-model run finished last would stand in for a hosted deployment.
 */
export function headlineRun<T extends RunRef>(runs: T[], profile: string | null | undefined): T | undefined {
  const own = profile ? runs.filter((r) => !r.ablation && r.run_id.endsWith(`_${profile}`)) : [];
  return latestRun(own.length ? own : runs);
}
