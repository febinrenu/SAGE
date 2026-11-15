import "server-only";

import { serverEnv } from "@/config/env.server";
import { proxy, type ProxyDeps } from "@/lib/bff/proxy";
import { demoFetch } from "@/lib/demo/store";
import { TokenBucket } from "@/lib/bff/rate-limit";

let deps: ProxyDeps | undefined;

function dependencies(): ProxyDeps {
  if (deps) return deps;
  const env = serverEnv();
  deps = {
    settings: {
      baseUrl: env.SAGE_API_BASE_URL,
      apiKey: env.SAGE_API_KEY,
      askLimitPerMinute: env.SAGE_BFF_ASK_LIMIT_PER_MIN,
      trustedClientHeader: env.SAGE_TRUST_PROXY_HEADER,
    },
    fetch: env.SAGE_DEMO_SNAPSHOT_DIR ? demoFetch(env.SAGE_DEMO_SNAPSHOT_DIR) : fetch,
    bucket: new TokenBucket(env.SAGE_BFF_ASK_LIMIT_PER_MIN),
    newId: () => crypto.randomUUID(),
  };
  return deps;
}

type Context = { params: Promise<{ path: string[] }> };

export async function GET(request: Request, context: Context): Promise<Response> {
  const { path } = await context.params;
  return proxy(request, path, dependencies());
}

export async function POST(request: Request, context: Context): Promise<Response> {
  const { path } = await context.params;
  return proxy(request, path, dependencies());
}
