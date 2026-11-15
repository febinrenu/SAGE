/**
 * The only backend routes the browser can reach, through /api/sage/<path>.
 * Anything else is a 404 in the backend's error-envelope shape.
 */

export type Method = "GET" | "POST";

export interface Route {
  method: Method;
  /** Path segments; ":id" matches one safe segment. */
  pattern: readonly string[];
  /** Upstream timeout in milliseconds. */
  timeoutMs: number;
  /** Never cached anywhere: live state, or a request that must run every time. */
  live: boolean;
}

const READ_TIMEOUT = 10_000;
const ASK_TIMEOUT = 60_000;

function get(path: string, live = false): Route {
  return { method: "GET", pattern: path.split("/"), timeoutMs: READ_TIMEOUT, live };
}

export const ROUTES: readonly Route[] = [
  { method: "POST", pattern: ["ask"], timeoutMs: ASK_TIMEOUT, live: true },
  get("health", true),
  get("ready", true),
  get("overview"),
  get("source-quality"),
  get("documents"),
  get("documents/:id"),
  get("facts"),
  get("facts/:id"),
  get("conflicts"),
  get("changes"),
  get("examples"),
  get("reliability"),
  get("activity", true),
  get("conversations/:id", true),
  get("models"),
  get("models/status", true),
  get("evaluations"),
  get("evaluations/:id"),
  get("evaluations/:id/responses"),
  get("evaluations/:id/report"),
  get("evaluations/:id/calibration"),
  get("evaluations/:id/retrieval"),
];

/** One path segment: letters, digits, dot, underscore, hyphen. No traversal, no separators. */
const SAFE_SEGMENT = /^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$/;

export function isSafeSegment(segment: string): boolean {
  return SAFE_SEGMENT.test(segment) && !segment.includes("..");
}

export function matchRoute(method: string, segments: readonly string[]): Route | undefined {
  if (!segments.every(isSafeSegment)) return undefined;
  return ROUTES.find(
    (route) =>
      route.method === method &&
      route.pattern.length === segments.length &&
      route.pattern.every((part, i) => part === ":id" || part === segments[i]),
  );
}
