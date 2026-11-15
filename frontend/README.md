# Web app

The landing page and the workspace for the support agent. It talks to the Django API only through its
own server (see [ADR-013](../docs/decisions/ADR-013-same-origin-proxy-for-the-web-app.md)); the browser
never sees an API key. What each page shows, the design system and the landing page's architecture are
in [docs/web.md](../docs/web.md).

## Run it

Requirements: Node 22.12 or later and pnpm 9 (`corepack enable` provides it). The API must be running;
from the repository root, `make serve` starts it on port 8000 with the extractive profile (no key).

```bash
pnpm install
cp .env.example .env.local     # defaults point at http://127.0.0.1:8000
pnpm dev                       # http://localhost:3000
```

Or run everything in Docker from the repository root: `docker compose up --build` (web on :3000, API on
:8000, no key needed). `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build` runs
production settings, requires `SECRET_KEY`, `SAGE_API_KEYS` and `SAGE_WEB_API_KEY`, and publishes only
the web port.

### Settings (server-side only)

| Variable | Default | Purpose |
|---|---|---|
| `SAGE_API_BASE_URL` | `http://127.0.0.1:8000` | Where the API listens |
| `SAGE_API_KEY` | empty | Bearer key the server adds to API calls; required when the API runs production settings |
| `SAGE_BFF_ASK_LIMIT_PER_MIN` | `30` | Questions per minute per visitor |
| `SAGE_TRUST_PROXY_HEADER` | empty | Header that carries the visitor address behind a trusted reverse proxy |
| `NEXT_PUBLIC_SITE_URL` | `http://localhost:3000` | Public address for canonical links and social images (build time) |

## Check it

```bash
pnpm lint            # ESLint, including the landing/workspace import boundaries
pnpm typecheck       # TypeScript, strict
pnpm test            # unit and screen tests (pnpm test:coverage enforces the floor)
pnpm build           # production build
pnpm budget          # gzip JavaScript budgets per route (after a build)
pnpm gen:api:check   # generated API types match src/lib/api/openapi.json
pnpm e2e             # browser journeys against a running API (starts the web server if needed)
pnpm check           # lint, typecheck, test, build, budget
```

After an API change, `make web-schema` from the repository root regenerates `openapi.json` and the types.
For the browser tests, install Chromium once with `pnpm exec playwright install chromium`.

## Layout

```
src/
  app/            routes: (marketing) landing, (app)/app workspace, api/sage proxy, metadata routes
  landing/        landing page only: chapters, WebGL scene, scroll orchestration
  features/       one folder per workspace area (ask, knowledge, evidence, evaluation, platform)
  components/     shell, UI primitives, charts
  lib/            API client and queries, proxy logic, storage, formatting
  config/         brand name and description; validated server settings
  styles/, design/  design tokens (CSS, and the same values for charts and shaders)
tests/            unit/, components/ (Vitest), e2e/ (Playwright), support/
scripts/          bundle budget and API type checks
```

## Dependencies

Versions are pinned exactly in `package.json`; `pnpm-lock.yaml` is committed.

| Package | Why |
|---|---|
| `next`, `react`, `react-dom` | App Router, Server Components, partial prerendering, route handlers for the proxy |
| `@tanstack/react-query` | Caching, retries and loading states for every API read; the `/ask` mutation |
| `openapi-fetch` (+ `openapi-typescript`, dev) | Typed API client generated from the backend's OpenAPI document |
| `zod` | Runtime validation of `/ask` responses and of server settings |
| `@radix-ui/react-dialog`, `-popover`, `-tooltip`, `-collapsible` | Accessible overlay and disclosure behaviour (focus, keyboard, ARIA) |
| `cmdk` | Command palette |
| `@tanstack/react-table`, `@tanstack/react-virtual` | Sortable, virtualised document table |
| `d3-scale`, `d3-shape` | Scales and paths for charts drawn as plain SVG |
| `react-markdown`, `remark-gfm`, `rehype-sanitize` | Rendering evaluation reports safely (no raw HTML) |
| `motion` | Short workspace transitions (workspace only) |
| `@phosphor-icons/react` | Icons |
| `geist` | Self-hosted Geist Sans and Mono fonts |
| `three`, `@react-three/fiber` | The landing page's WebGL scene (landing only, lazy chunk) |
| `gsap`, `lenis` | Landing scroll choreography and smooth scrolling (landing only, loaded after first paint) |
| `server-only` | Fails the build if a server module (the one holding the key) is imported by client code |
| `tailwindcss`, `@tailwindcss/turbopack` (dev) | Styling from the design tokens |
| `vitest`, `@vitest/coverage-v8`, `jsdom`, `@testing-library/*`, `@vitejs/plugin-react` (dev) | Unit and screen tests |
| `@playwright/test`, `@axe-core/playwright`, `yaml` (dev) | Browser journeys, accessibility checks, reading the gold questions at test time |
| `eslint`, `eslint-config-next`, `typescript`, `@types/*` (dev) | Lint and types |

Licences of these packages are listed in [docs/third-party-notices.md](../docs/third-party-notices.md).
