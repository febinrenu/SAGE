# ADR-013: The web app reaches the API only through a same-origin proxy

Status: accepted

## Context

The web app needs every read route and `POST /ask`. In production the API requires a bearer key. A key in
the browser is a key anyone can copy, and calling the API cross-origin would also need CORS for every
deployment address and would expose every API route, not just the ones the app uses.

## Decision

The browser calls `/api/sage/<path>` on its own origin. A route handler in the web server
(`frontend/src/app/api/sage/[...path]/route.ts`, logic in `src/lib/bff/`) forwards the call to the Django
API and adds the key, which it reads from server-only settings. The proxy:

- forwards only an allow-list of method and path pairs (`src/lib/bff/allowlist.ts`); anything else is a
  404 in the API's own error envelope;
- re-encodes each path segment and rejects traversal, empty segments and over-long queries;
- caps JSON bodies at 16 KiB and forwards only `content-type`, `x-request-id` and `retry-after`; cookies,
  authorization and forwarding headers from the browser are dropped;
- times out reads after 10 s and `/ask` after 60 s, answering 504 `upstream_timeout`, or 502
  `upstream_unavailable` when the API cannot be reached;
- limits questions per visitor (token bucket, 30 a minute by default); the visitor address comes from a
  forwarding header only when one is configured as trusted;
- keeps or creates a request id, so a failure shown in the UI can be found in the API's logs.

Server Components (the landing page's numbers) call the API directly from the server with the same key.

## Consequences

- No key, API address or provider name reaches a browser bundle; a unit test fails if the key is read
  outside `server-only` modules, and the bundle is checked for it in the hardening pass.
- The API can stay on an internal network (the production Compose file publishes only the web port).
- Each new API route the app uses must be added to the allow-list; this is deliberate.
- The proxy adds one network hop. It is on the same host or region as the API, and `/ask` time is
  dominated by the model, so the cost is small.
