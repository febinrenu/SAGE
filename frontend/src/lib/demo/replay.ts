/**
 * The static demo's stand-in for the API: a `fetch` that answers from responses recorded from
 * the real API. Nothing here computes an answer; it only looks up what the real system returned.
 *
 * Lists the screens filter or page (documents, a run's responses) are recorded whole and
 * filtered here with the API's own rules, so every filter still works. A question that was not
 * recorded gets an honest error, never an invented answer.
 */

import { brand } from "@/config/brand";

export interface DemoAsk {
  /** The recorded response to a first question, with its conversation id. */
  response: Record<string, unknown>;
  /** Recorded replies to that response (a clarifying question's options), keyed like questions. */
  branches?: Record<string, Record<string, unknown>>;
}

export interface SnapshotStore {
  /** A recorded GET response by its path and sorted query ("/api/v1/facts", "/api/v1/conflicts?status=resolved"). */
  get(key: string): Promise<unknown | undefined>;
  /** Recorded questions, keyed by `questionKey`. */
  asks(): Promise<Record<string, DemoAsk>>;
}

const STALE_THRESHOLD = 0.5; // the API's own threshold for a stale document
const DEFAULT_PAGE_SIZE = 50;
const MAX_PAGE_SIZE = 200;

/** How a question is matched: case, spacing and closing punctuation do not matter. */
export function questionKey(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ").trim().replace(/[\s.?!]+$/, "");
}

/** The lookup key of a GET: the path and its query, sorted so parameter order does not matter. */
export function getKey(pathname: string, params: URLSearchParams): string {
  const entries = [...params.entries()].filter(([, v]) => v !== "").sort(([a], [b]) => a.localeCompare(b));
  const query = new URLSearchParams(entries).toString();
  return query ? `${pathname}?${query}` : pathname;
}

function json(status: number, body: unknown, requestId: string): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", "x-request-id": requestId },
  });
}

function error(status: number, code: string, message: string, requestId: string): Response {
  return json(status, { error: { code, message, request_id: requestId, details: {} } }, requestId);
}

function flag(value: string | null): boolean | undefined {
  if (value === null || value === "") return undefined;
  return value === "true" || value === "1";
}

type Row = Record<string, unknown>;

function filterDocuments(rows: Row[], params: URLSearchParams): Row[] {
  const type = params.get("type");
  const dated = flag(params.get("dated"));
  const stale = flag(params.get("stale"));
  const q = (params.get("q") ?? "").toLowerCase();
  return rows.filter(
    (doc) =>
      (!type || doc.doc_type === type) &&
      (dated === undefined || doc.is_dated === dated) &&
      (stale === undefined || (Number(doc.staleness ?? 0) >= STALE_THRESHOLD) === stale) &&
      (!q || String(doc.title ?? "").toLowerCase().includes(q) || String(doc.doc_id ?? "").toLowerCase().includes(q)),
  );
}

function failed(row: Row): boolean {
  const scores = (row.scores ?? {}) as Row;
  return !(scores.status_ok === true && scores.correct !== false);
}

function filterResponses(runId: string, rows: Row[], params: URLSearchParams): Row {
  const wanted = (name: string) => params.get(name) || null;
  const failedOnly = flag(params.get("failed"));
  const kept = rows.filter(
    (row) =>
      (!wanted("item_id") || row.id === wanted("item_id")) &&
      (!wanted("status") || row.status === wanted("status")) &&
      (!wanted("level") || row.level === wanted("level")) &&
      (!wanted("split") || row.split === wanted("split")) &&
      (failedOnly === undefined || failed(row) === failedOnly),
  );
  const pageSize = Math.max(1, Math.min(Number(params.get("page_size")) || DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE));
  const page = Math.max(1, Number(params.get("page")) || 1);
  const start = (page - 1) * pageSize;
  return { run_id: runId, count: kept.length, page, page_size: pageSize, results: kept.slice(start, start + pageSize) };
}

const RESPONSES = /^\/api\/v1\/evaluations\/([^/]+)\/responses\/?$/;
const ACTIVITY_DAYS = [1, 7, 14, 30];

async function replayGet(store: SnapshotStore, url: URL, requestId: string): Promise<Response> {
  const path = url.pathname.replace(/\/+$/, "");
  const params = url.searchParams;
  if (path === "/api/v1/documents") {
    const all = (await store.get(path)) as { results?: Row[] } | undefined;
    if (!all) return error(404, "not_found", "Not recorded in this demo.", requestId);
    const results = filterDocuments(all.results ?? [], params);
    return json(200, { ...all, count: results.length, results }, requestId);
  }
  const responses = RESPONSES.exec(path);
  if (responses) {
    const runId = decodeURIComponent(responses[1]!);
    const all = (await store.get(path)) as { results?: Row[] } | undefined;
    if (!all) return error(404, "not_found", "No such run.", requestId);
    return json(200, filterResponses(runId, all.results ?? [], params), requestId);
  }
  if (path === "/api/v1/activity") {
    const days = Number(params.get("days")) || 7;
    const nearest = ACTIVITY_DAYS.reduce((a, b) => (Math.abs(b - days) < Math.abs(a - days) ? b : a));
    const recorded = await store.get(getKey(path, new URLSearchParams({ days: String(nearest) })));
    if (recorded) return json(200, recorded, requestId);
  }
  const recorded = await store.get(getKey(path, params));
  if (recorded === undefined) return error(404, "not_found", "This page was not recorded in the demo.", requestId);
  return json(200, recorded, requestId);
}

async function replayAsk(store: SnapshotStore, body: string, requestId: string): Promise<Response> {
  let question = "";
  let conversationId: string | null = null;
  try {
    const parsed = JSON.parse(body) as { question?: unknown; conversation_id?: unknown };
    question = typeof parsed.question === "string" ? parsed.question : "";
    conversationId = typeof parsed.conversation_id === "string" ? parsed.conversation_id : null;
  } catch {
    return error(400, "validation_error", "The request body must be JSON.", requestId);
  }
  const asks = await store.asks();
  const key = questionKey(question);
  if (conversationId) {
    // A reply inside a recorded conversation: one of the options it offered, or a new question.
    const root = Object.values(asks).find((a) => a.response.conversation_id === conversationId);
    const branch = root?.branches?.[key];
    if (branch) return json(200, { ...branch, conversation_id: conversationId, request_id: requestId }, requestId);
  }
  const recorded = asks[key];
  if (recorded) {
    const id = conversationId ?? recorded.response.conversation_id;
    return json(200, { ...recorded.response, conversation_id: id, request_id: requestId }, requestId);
  }
  return error(
    422,
    "demo_not_recorded",
    `This is a recorded demo, so it can only replay questions that were asked when it was recorded: try one of the example questions. Run ${brand.name} locally (see the README) to ask anything.`,
    requestId,
  );
}

/** A `fetch` that replays the recorded API. */
export function replayFetch(store: SnapshotStore): typeof fetch {
  return (async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : null;
    const url = new URL(request ? request.url : String(input));
    const method = (init?.method ?? request?.method ?? "GET").toUpperCase();
    const requestId =
      new Headers(init?.headers ?? request?.headers).get("x-request-id") ?? `demo-${Math.random().toString(36).slice(2, 10)}`;
    if (method === "POST" && /^\/api\/v1\/ask\/?$/.test(url.pathname)) {
      const body = typeof init?.body === "string" ? init.body : request ? await request.text() : "";
      return replayAsk(store, body, requestId);
    }
    if (method !== "GET") return error(405, "method_not_allowed", "The demo is read-only.", requestId);
    return replayGet(store, url, requestId);
  }) as typeof fetch;
}
