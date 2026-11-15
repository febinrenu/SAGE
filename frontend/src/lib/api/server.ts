import "server-only";

import createClient from "openapi-fetch";

import { serverEnv } from "@/config/env.server";
import { demoFetch } from "@/lib/demo/store";

import type { paths } from "./schema";

/**
 * The server's typed client, used by Server Components (the landing page's live numbers).
 * It calls the API directly with the server-held key and gives up quickly: a page must render
 * without numbers rather than wait on a slow backend.
 */
export function serverApi(timeoutMs = 4000) {
  const env = serverEnv();
  const send = env.SAGE_DEMO_SNAPSHOT_DIR ? demoFetch(env.SAGE_DEMO_SNAPSHOT_DIR) : fetch;
  return createClient<paths>({
    baseUrl: env.SAGE_API_BASE_URL.replace(/\/+$/, ""),
    headers: env.SAGE_API_KEY ? { authorization: `Bearer ${env.SAGE_API_KEY}` } : {},
    fetch: (request: Request) => send(request, { signal: AbortSignal.timeout(timeoutMs) }),
  });
}

/** Run a call and return its data, or null on any failure (offline, timeout, error status). */
export async function orNull<T>(
  call: Promise<{ data?: T; response: Response }>,
): Promise<T | null> {
  try {
    const result = await call;
    return result.response.ok && result.data !== undefined ? result.data : null;
  } catch {
    return null;
  }
}
