# ADR-014: Frontend stack, and a hard boundary between the landing page and the workspace

Status: accepted

## Context

The web app has two very different halves. The workspace is a data tool: tables, filters, the
assistant, evidence and evaluation pages. It should load fast and stay plain. The landing page tells
the product's story with a real-time WebGL scene and scroll choreography, which needs large libraries
that the workspace must never pay for.

## Decision

- **Next.js (App Router) with React and TypeScript in strict mode.** Server Components render the shell
  and the landing page's numbers; Client Components hold interaction. Cache Components and partial
  prerendering keep static parts static.
- **Data:** TanStack Query for every read and the `/ask` mutation; types generated from the API's
  OpenAPI document (`openapi-typescript` + `openapi-fetch`); the `/ask` response is also validated at
  runtime with zod, so a malformed answer is an error state, never a half-rendered answer. CI fails when
  the committed schema or types drift from what Django generates.
- **Styling:** Tailwind CSS v4 reading design tokens from one CSS file (`src/styles/tokens.css`), mirrored
  for charts and shaders in `src/design/tokens.ts`; a test keeps the two identical and checks contrast.
- **Primitives:** Radix (dialog, popover, tooltip, collapsible) for accessible behaviour, cmdk for the
  command palette, TanStack Table and Virtual for the document table, d3-scale and d3-shape for charts
  drawn as plain SVG, react-markdown with rehype-sanitize for reports (raw HTML never rendered).
- **No chart library.** The original plan named Recharts for the standard charts. Every chart the app
  needs turned out to be a bar list, a stacked bar, day columns, a Beta density curve, a reliability
  diagram or the fact constellation; each is a few dozen lines of SVG with d3 scales, prints its values
  as text (no reading off an axis), and follows the design tokens exactly. Recharts would have been a
  large dependency in every workspace bundle for none of them, so it was removed.
- **Motion:** Motion in the workspace (short, interruptible transitions, off when the reader asks for
  reduced motion); GSAP with ScrollTrigger and Lenis, and three.js with React Three Fiber, on the
  landing page only.
- **Boundaries enforced by lint:** files under `src/features`, `src/components` and the workspace routes
  cannot import three.js, React Three Fiber, GSAP, Lenis or anything under `src/landing`; the landing page
  cannot import Motion or workspace features. A unit test repeats the check.
- **Budgets enforced in CI** (`pnpm budget`, gzip): landing initial JavaScript 180 KB (the 3D scene is a
  separate lazy chunk with its own 350 KB budget, and the scroll libraries load after first paint);
  workspace routes 350 KB.

## Consequences

- The workspace never downloads the 3D or scroll libraries, and the landing page is readable and
  interactive before any of them arrive.
- Generated types make an API change visible at compile time in the app.
- Next.js is a large dependency with frequent major versions; the version is pinned and the build is
  checked in CI.
