import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// The App Router's hooks need its runtime; components only read the path and navigate.
export const router = { push: vi.fn(), replace: vi.fn(), prefetch: vi.fn(), back: vi.fn(), refresh: vi.fn() };
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/app/evidence/facts",
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
}));

// jsdom has no matchMedia; components ask it about colour scheme and reduced motion.
if (!window.matchMedia) {
  window.matchMedia = (query: string) =>
    ({
      matches: query.includes("reduce"),
      media: query,
      onchange: null,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
      dispatchEvent: () => false,
    }) as MediaQueryList;
}

// jsdom does not lay out: no resize observation and no scrolling.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView ??= function scrollIntoView() {};

// jsdom replaces AbortController, but fetch's Request is Node's and rejects a jsdom signal.
// Tests drop such signals (cancelling is exercised in the browser tests instead).
const NativeRequest = globalThis.Request;
const NativeSignal = new NativeRequest("http://localhost/").signal.constructor as typeof AbortSignal;
globalThis.Request = class extends NativeRequest {
  constructor(input: RequestInfo | URL, init?: RequestInit) {
    if (init instanceof NativeRequest) {
      // Copying from another request: carry its fields over explicitly.
      super(input, { method: init.method, headers: init.headers, body: init.body, signal: init.signal, duplex: "half" } as RequestInit);
    } else if (init?.signal && !(init.signal instanceof NativeSignal)) {
      const { signal: _dropped, ...rest } = init;
      super(input, rest);
    } else {
      super(input, init);
    }
  }
} as typeof Request;

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});
