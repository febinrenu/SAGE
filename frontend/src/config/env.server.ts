import "server-only";

import { z } from "zod";

/**
 * Server-only settings, validated once. The API key never reaches a browser bundle:
 * this module imports "server-only", so a client import fails the build.
 */
const schema = z.object({
  SAGE_API_BASE_URL: z.url().default("http://127.0.0.1:8000"),
  SAGE_API_KEY: z.string().min(1).optional(),
  SAGE_BFF_ASK_LIMIT_PER_MIN: z.coerce.number().int().positive().default(30),
  SAGE_TRUST_PROXY_HEADER: z.string().min(1).optional(),
});

export type ServerEnv = z.infer<typeof schema>;

let cached: ServerEnv | undefined;

export function serverEnv(): ServerEnv {
  if (cached) return cached;
  const parsed = schema.safeParse({
    SAGE_API_BASE_URL: process.env.SAGE_API_BASE_URL || undefined,
    SAGE_API_KEY: process.env.SAGE_API_KEY || undefined,
    SAGE_BFF_ASK_LIMIT_PER_MIN: process.env.SAGE_BFF_ASK_LIMIT_PER_MIN || undefined,
    SAGE_TRUST_PROXY_HEADER: process.env.SAGE_TRUST_PROXY_HEADER || undefined,
  });
  if (!parsed.success) {
    throw new Error(`Invalid server environment: ${z.prettifyError(parsed.error)}`);
  }
  cached = parsed.data;
  return cached;
}

/** For tests only: forget the cached settings so a changed environment is read again. */
export function resetServerEnvForTests(): void {
  cached = undefined;
}
