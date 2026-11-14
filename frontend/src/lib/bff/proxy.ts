import { matchRoute, type Route } from "./allowlist";
import { TokenBucket } from "./rate-limit";

/**
 * The backend-for-frontend proxy. It forwards allow-listed requests to the API with the
 * server-held key, enforces size and time limits, propagates request ids, and maps failures
 * to the backend's own error envelope, so the browser sees one consistent error shape.
 */

export interface ProxySettings {
  baseUrl: string;
  apiKey?: string;
  askLimitPerMinute: number;
  trustedClientHeader?: string;
}

export interface ProxyDeps {
  settings: ProxySettings;
  fetch: typeof fetch;
  bucket: TokenBucket;
  newId: () => string;
}

export const MAX_BODY_BYTES = 16 * 1024;
const REQUEST_ID = /^[A-Za-z0-9._-]{1,64}$/;
const MAX_QUERY_LENGTH = 2048;
const PASSED_HEADERS = ["content-type", "x-request-id", "retry-after"] as const;

export function envelope(
  status: number,
  code: string,
  message: string,
  requestId: string,
  extra: Record<string, string> = {},
): Response {
  return new Response(
    JSON.stringify({ error: { code, message, request_id: requestId, details: {} } }),
    {
      status,
      headers: {
        "content-type": "application/json",
        "x-request-id": requestId,
        "cache-control": "no-store",
        ...extra,
      },
    },
  );
}

function clientKey(request: Request, header: string | undefined): string {
  if (!header) return "local";
  const value = request.headers.get(header);
  return value ? value.split(",")[0]!.trim() : "local";
}

async function readBody(request: Request): Promise<string | null> {
  const declared = Number(request.headers.get("content-length") ?? "0");
  if (declared > MAX_BODY_BYTES) return null;
  const text = await request.text();
  return new TextEncoder().encode(text).length > MAX_BODY_BYTES ? null : text;
}

function cacheControl(route: Route, status: number): string {
  if (route.live || status >= 400) return "no-store";
  return "public, max-age=0, s-maxage=60, stale-while-revalidate=300";
}

export async function proxy(
  request: Request,
  segments: readonly string[],
  deps: ProxyDeps,
): Promise<Response> {
  const incoming = request.headers.get("x-request-id");
  const requestId = incoming && REQUEST_ID.test(incoming) ? incoming : deps.newId();

  const route = matchRoute(request.method, segments);
  if (!route) return envelope(404, "not_found", "No such route.", requestId);

  const url = new URL(request.url);
  if (url.search.length > MAX_QUERY_LENGTH) {
    return envelope(400, "validation_error", "The query string is too long.", requestId);
  }

  const headers = new Headers({ accept: "application/json", "x-request-id": requestId });
  if (deps.settings.apiKey) headers.set("authorization", `Bearer ${deps.settings.apiKey}`);

  let body: string | undefined;
  if (route.method === "POST") {
    const type = (request.headers.get("content-type") ?? "").split(";")[0]!.trim().toLowerCase();
    if (type !== "application/json") {
      return envelope(415, "unsupported_media_type", "Content-Type must be application/json.", requestId);
    }
    const text = await readBody(request);
    if (text === null) {
      return envelope(413, "payload_too_large", `Request body must be at most ${MAX_BODY_BYTES} bytes.`, requestId);
    }
    const wait = deps.bucket.take(clientKey(request, deps.settings.trustedClientHeader));
    if (wait > 0) {
      return envelope(429, "rate_limited", "Too many questions; please wait a moment.", requestId, {
        "retry-after": String(wait),
      });
    }
    body = text;
    headers.set("content-type", "application/json");
  }

  const upstreamPath = segments.map(encodeURIComponent).join("/");
  const target = `${deps.settings.baseUrl.replace(/\/+$/, "")}/api/v1/${upstreamPath}${url.search}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), route.timeoutMs);
  let upstream: Response;
  try {
    upstream = await deps.fetch(target, {
      method: route.method,
      headers,
      body,
      signal: controller.signal,
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    const timedOut = controller.signal.aborted;
    return timedOut
      ? envelope(504, "upstream_timeout", "The service took too long to respond.", requestId)
      : envelope(502, "upstream_unavailable", "The service is unreachable.", requestId);
  } finally {
    clearTimeout(timer);
  }

  const out = new Headers({ "cache-control": cacheControl(route, upstream.status) });
  for (const name of PASSED_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  if (!out.has("x-request-id")) out.set("x-request-id", requestId);
  if (upstream.status >= 500 && upstream.status !== 503) {
    // Never pass an upstream server error page or stack trace through.
    return envelope(502, "upstream_error", "The service failed to answer.", requestId);
  }
  return new Response(await upstream.arrayBuffer(), { status: upstream.status, headers: out });
}
