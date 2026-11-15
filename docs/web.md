# The web app

The web app in `frontend/` has two halves: a landing page that tells the product's story, and a
workspace where support staff and reviewers use the assistant and inspect everything behind its answers.
Both read only from the API; nothing about the knowledge base is written into the web app's code
(a unit test checks for document names, titles and evaluation questions).

- Stack and boundaries: [ADR-014](decisions/ADR-014-frontend-stack-and-boundaries.md)
- How the browser reaches the API: [ADR-013](decisions/ADR-013-same-origin-proxy-for-the-web-app.md)
- Accounts and history: [ADR-015](decisions/ADR-015-no-accounts-local-history.md)
- Running, testing and the dependency list: [frontend/README.md](../frontend/README.md)

## Pages

| Route | Page | What it shows |
|---|---|---|
| `/` | Landing | Ten chapters on how the assistant decides; live numbers from `/overview` and the latest evaluation run; a real evaluated answer as the citation example; a live demo through the proxy |
| `/app` | Overview | Corpus and evidence counts, fact states, document types, reliability, the latest evaluation, recent activity, readiness |
| `/app/ask`, `/app/ask/[id]` | Assistant | Composer; one card per answer with its outcome, inline numbered citations, conflicts, clarifying options, model, latency, confidence (marked uncalibrated), request id, copy as Markdown, and "Why this answer" (reasoning, rule, stage timings). The thread is rebuilt from the server on reload |
| `/app/knowledge`, `/[docId]` | Documents | Filterable, sortable, virtualised table (filters live in the URL); a document's passages with deep links, quarantine notices (never the removed text) and claims |
| `/app/knowledge/quality` | Source quality | Undated pages and inferred bounds, duplicate clusters, uncertain types, manual corrections, the quarantine log, the count of internal documents excluded |
| `/app/evidence`, `/facts/[key]` | Facts | Every fact with its status; a fact's value, basis, claims by role and a constellation of claims, relations and changelog events |
| `/app/evidence/conflicts` | Conflicts | Unresolved first, with the values on each side and the basis |
| `/app/evidence/timeline` | Changes | Changelog events by year, renames, entries that could not be parsed |
| `/app/evidence/reliability` | Reliability | Learned reliability per document type as Beta curves, per document, and the changelog anchor check |
| `/app/evaluation`, `/[runId]` | Evaluation | Committed runs; a run's metrics with definitions, breakdowns by level, split and model, consistency, latency, every failure, the harness report |
| `/app/evaluation/[runId]/questions/[id]` | Question | Every run of one question side by side, with its scores |
| `/app/evaluation/[runId]/calibration`, `/retrieval` | Confidence, retrieval | Reliability diagram with ECE, Brier and AUROC on the test split; recall by retrieval ablation |
| `/app/evaluation/compare` | Compare | Two runs' metrics and the questions whose outcome changed |
| `/app/models` | Models | Profiles and fallback chains, which keys are configured (yes or no only), recent outcomes |
| `/app/safety` | Safety | Quarantined spans by detector, refusals and abstentions, leak rates from the latest run, how the guards work |
| `/app/how-it-works` | How it decides | The pipeline with live counts, the decision order, limitations |
| `/app/history`, `/app/settings` | History, settings | Conversations started in this browser; theme, motion, density, default model profile |

Every data page has a loading skeleton shaped like its content, an empty state, an error state with the
error code and a copyable request id, and a "not ready" state that lists the reasons the API gave.

Across the workspace: a command palette (Ctrl+K or Cmd+K) over pages, documents and facts; keyboard
shortcuts (`?` lists them, `g` then a letter jumps to a page, `n` starts a new question; none fire while
typing); short confirmations for copy and clear actions, announced to screen readers; and on phones the
Assistant's evidence panel opens as a full-screen sheet.

## Design system

Tokens (`src/styles/tokens.css`) define colour, type, radius, elevation and motion for a light and a dark
theme; Tailwind reads them through `@theme`. Outcomes always have a shape and a word as well as a colour:
answered (lime), clarify (lavender), abstained (aqua), refused (charcoal), unresolved (amber). Superseded
or stale evidence is drawn frosted and hatched. Body text meets WCAG AA contrast in both themes (a unit
test checks the token values).

Theme, motion and density are applied before first paint by a small inline script, so a page never
flashes the wrong theme. "Reduce motion" in Settings, or the system setting, turns off animation in the
workspace and swaps the landing scene for a still poster.

## Landing page

One fixed WebGL canvas sits behind ten scroll chapters. Each document is a translucent plate; each
chapter moves the plates into a formation (a tower of pages, strata by year with superseded pages
frosted, two plates splitting apart for a conflict, a beam picking the evidence for a question, a grid for
the measured results). Scroll progress drives the scene through a small store read inside the render
loop, so scrolling never re-renders React. Fine evidence dust drifts through the strata and is drawn
toward the query beam in the retrieval chapter and while the live demo waits for an answer; a faint
film grain and vignette sit over the scene. In the citations chapter, pointing at or focusing a marker
draws a line to the passage it cites.

- **Quality tiers.** High (120 plates) on capable desktops, Medium (84), Low (42, lower pixel ratio) on
  small or touch screens, and a static CSS poster without WebGL or with reduced motion. A frame budget
  lowers the pixel ratio and then the tier when frames stay above 25 ms.
- **Loading order.** The text is server-rendered and readable first; the hero entrance is CSS only;
  scroll smoothing and reveals (GSAP, Lenis) arrive after first paint; the scene loads when the browser
  is idle. On the Low tier (small or touch screens) both wait for the first scroll or touch. Initial JavaScript is 163 KB gzip against a 180 KB budget; the scene chunk is 241 KB against
  350 KB.
- **Controls.** "Pause motion" stops rendering and smoothing and is remembered; the chapter index (rail on
  desktop, sheet on small screens) links to every chapter.
- **Numbers.** Counts and evaluation figures come from the API when the page is generated and refresh
  every few minutes; if the API is down the page renders without them.

## Testing

- `pnpm test`: unit and screen tests (Vitest, Testing Library). Every workspace screen is rendered from
  data generated from the OpenAPI document and again with a failing API. Coverage floor 78% of lines.
- `pnpm e2e`: Playwright against the real API (extractive profile) and the production build. Journeys
  J1 to J10 run on desktop: landing, citations into documents, abstain and refuse without internal
  content, clarify and follow-up, filters in the URL, facts and constellation, run numbers equal to the
  API, outage and recovery, throttling countdown, keyboard only. Every route is also checked at 1440,
  1280, 1024, 768, 390 and 360 px wide and with reduced motion for horizontal overflow, console errors
  and serious accessibility violations (axe).
- `pnpm budget`: gzip budgets per route. `pnpm gen:api:check` and the CI schema job: the committed API
  schema and types match the Django API.

Two journeys simulate failure in the browser rather than on the server: the outage journey answers
every proxy call with 503 and then lets them through, and the throttling journey answers `/ask` with 429.
The proxy's own limit and timeouts are covered by unit tests.

## Measured

Lighthouse 12 on the landing page, production build served locally (15 Nov 2026):

| Preset | Performance | Accessibility | Best practices | SEO | LCP | CLS | Total blocking time |
|---|---|---|---|---|---|---|---|
| Desktop | 94 | 100 | 100 | 100 | 0.6 s | 0 | 190 ms |
| Mobile (simulated slow 4G, 4x CPU) | 76 | 100 | 100 | 100 | 3.2 s | 0 | 690 ms |

On mobile most of the blocking time is React hydrating the page under the 4x CPU slowdown; the WebGL
scene and the scroll effects are not loaded until the visitor first scrolls or touches the page.
Frame timing on real hardware is not recorded yet (see below).

## Known limits

- Frame timing is not a CI gate (CI renders WebGL in software); tiers step down at run time instead.
- Conversation history is per browser (ADR-015).
- The Content Security Policy allows inline scripts and styles, because the framework streams inline
  payloads and per-request nonces would make every page dynamic. Everything else is limited to the
  same origin.
