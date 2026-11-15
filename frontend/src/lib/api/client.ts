import createClient, { type Middleware } from "openapi-fetch";

import { ApiError, fromEnvelope, offlineError } from "./errors";
import type { paths } from "./schema";

/**
 * The browser's typed client. Paths are the backend's own (`/api/v1/...`, from its OpenAPI);
 * a middleware sends them through the same-origin proxy at `/api/sage/...`, which adds the
 * server-held key. The browser never sees a key.
 */
const throughProxy: Middleware = {
  onRequest({ request }) {
    const url = new URL(request.url);
    url.pathname = url.pathname.replace(/^\/(api\/v1\/|)/, "/api/sage/").replace(/\/+$/, "");
    return new Request(url, request);
  },
};

function origin(): string {
  return typeof window === "undefined" ? "http://localhost" : window.location.origin;
}

// Looks `fetch` up per call (not once at import), so polyfills and test doubles always apply.
export const api = createClient<paths>({ baseUrl: origin(), fetch: (request: Request) => globalThis.fetch(request) });
api.use(throughProxy);

interface Result<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

/** Return the data of a call, or throw an `ApiError` carrying the backend's envelope. */
export async function unwrap<T>(call: Promise<Result<T>>): Promise<T> {
  let result: Result<T>;
  try {
    result = await call;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw offlineError();
  }
  if (!result.response.ok || result.data === undefined) {
    throw fromEnvelope(result.response, result.error);
  }
  return result.data;
}

export { ApiError };
