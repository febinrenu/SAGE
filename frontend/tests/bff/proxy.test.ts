import { describe, expect, it, vi } from "vitest";

import { matchRoute } from "@/lib/bff/allowlist";
import { MAX_BODY_BYTES, proxy, type ProxyDeps } from "@/lib/bff/proxy";
import { TokenBucket } from "@/lib/bff/rate-limit";

const KEY = "server-side-test-key"; // pragma: allowlist secret

function deps(upstream: (url: string, init: RequestInit) => Promise<Response>, perMinute = 30): ProxyDeps {
  return {
    settings: { baseUrl: "http://api.internal:8000/", apiKey: KEY, askLimitPerMinute: perMinute },
    fetch: vi.fn(upstream) as unknown as typeof fetch,
    bucket: new TokenBucket(perMinute, () => 0),
    newId: () => "generated-id",
  };
}

const ok = () => Promise.resolve(new Response('{"ok":true}', { status: 200, headers: { "content-type": "application/json" } }));

function get(path: string, headers: Record<string, string> = {}): Request {
  return new Request(`http://web.local/api/sage/${path}`, { headers });
}

function post(body: string, headers: Record<string, string> = { "content-type": "application/json" }): Request {
  return new Request("http://web.local/api/sage/ask", { method: "POST", body, headers });
}

describe("allowlist", () => {
  it("matches only the routes the frontend needs", () => {
    expect(matchRoute("GET", ["documents", "pricing.md"])).toBeDefined();
    expect(matchRoute("GET", ["evaluations", "run1", "responses"])).toBeDefined();
    expect(matchRoute("POST", ["ask"])).toBeDefined();
    expect(matchRoute("GET", ["ask"])).toBeUndefined();
    expect(matchRoute("POST", ["documents"])).toBeUndefined();
    expect(matchRoute("GET", ["admin"])).toBeUndefined();
  });

  it.each(["..", "../etc", "a b", "%2e%2e", "x\\y", ".hidden", "a/b"])(
    "rejects unsafe segments %j",
    (segment) => {
      expect(matchRoute("GET", ["documents", segment])).toBeUndefined();
    },
  );
});

describe("proxy", () => {
  it("forwards to the versioned API with the server key and a request id", async () => {
    const d = deps(ok);
    const response = await proxy(get("documents?type=faq"), ["documents"], d);
    expect(response.status).toBe(200);
    const [url, init] = (d.fetch as ReturnType<typeof vi.fn>).mock.calls[0]!;
    expect(url).toBe("http://api.internal:8000/api/v1/documents?type=faq");
    const headers = new Headers(init.headers);
    expect(headers.get("authorization")).toBe(`Bearer ${KEY}`);
    expect(headers.get("x-request-id")).toBe("generated-id");
    expect(response.headers.get("cache-control")).toContain("s-maxage");
  });

  it("drops the browser's credentials and cookies and keeps a valid request id", async () => {
    const d = deps(ok);
    await proxy(
      get("facts", { authorization: "Bearer stolen", cookie: "session=1", "x-request-id": "abc-123" }),
      ["facts"],
      d,
    );
    const headers = new Headers((d.fetch as ReturnType<typeof vi.fn>).mock.calls[0]![1].headers);
    expect(headers.get("authorization")).toBe(`Bearer ${KEY}`);
    expect(headers.get("cookie")).toBeNull();
    expect(headers.get("x-request-id")).toBe("abc-123");
  });

  it("replaces a hostile request id", async () => {
    const d = deps(ok);
    const response = await proxy(get("facts", { "x-request-id": "<script>" }), ["facts"], d);
    expect(response.headers.get("x-request-id")).toBe("generated-id");
  });

  it("answers unknown routes with the error envelope and never calls the API", async () => {
    const d = deps(ok);
    const response = await proxy(get("admin"), ["admin"], d);
    expect(response.status).toBe(404);
    expect((await response.json()).error.code).toBe("not_found");
    expect(d.fetch).not.toHaveBeenCalled();
  });

  it("rejects bodies that are too large or not JSON before calling the API", async () => {
    const d = deps(ok);
    const big = await proxy(post("x".repeat(MAX_BODY_BYTES + 1)), ["ask"], d);
    expect(big.status).toBe(413);
    const text = await proxy(post("{}", { "content-type": "text/plain" }), ["ask"], d);
    expect(text.status).toBe(415);
    expect(d.fetch).not.toHaveBeenCalled();
  });

  it("limits questions per client and says when to retry", async () => {
    const d = deps(ok, 1);
    expect((await proxy(post('{"question":"a"}'), ["ask"], d)).status).toBe(200);
    const limited = await proxy(post('{"question":"b"}'), ["ask"], d);
    expect(limited.status).toBe(429);
    expect(Number(limited.headers.get("retry-after"))).toBeGreaterThan(0);
  });

  it("maps a timeout to 504 and an unreachable API to 502", async () => {
    vi.useFakeTimers();
    const hanging = deps((_, init) =>
      new Promise((_, reject) => init.signal?.addEventListener("abort", () => reject(new Error("abort")))),
    );
    const pending = proxy(get("overview"), ["overview"], hanging);
    await vi.advanceTimersByTimeAsync(10_001);
    expect((await pending).status).toBe(504);
    vi.useRealTimers();
    const down = deps(() => Promise.reject(new TypeError("connect ECONNREFUSED")));
    const response = await proxy(get("overview"), ["overview"], down);
    expect(response.status).toBe(502);
    expect((await response.json()).error.code).toBe("upstream_unavailable");
  });

  it("passes readiness errors through but never an upstream server error page", async () => {
    const notReady = deps(() => Promise.resolve(new Response('{"error":{"code":"not_ready"}}', { status: 503 })));
    expect((await proxy(get("ready"), ["ready"], notReady)).status).toBe(503);
    const crashed = deps(() => Promise.resolve(new Response("Traceback (most recent call last)", { status: 500 })));
    const response = await proxy(get("overview"), ["overview"], crashed);
    expect(response.status).toBe(502);
    expect(await response.text()).not.toContain("Traceback");
  });

  it("never caches live or failed responses", async () => {
    const d = deps(ok);
    const live = await proxy(get("ready"), ["ready"], d);
    expect(live.headers.get("cache-control")).toBe("no-store");
  });
});
