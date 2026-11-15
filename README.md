# Sage

Sage is a support agent for the Paperkite knowledge base, built for the "Know What You Don't Know"
assignment. The knowledge base is messy on purpose: stale pages with no warning, near-duplicates, renamed
products, contradicting numbers, internal notes and text aimed at AI assistants. Sage's job is to answer
only when the documents support it, say which source it trusted when they disagree, and say plainly when
they do not answer.

The idea that runs through the whole system:

> **Sage judges the evidence before it writes anything.** Whether to answer, abstain, ask a question or
> refuse, which source wins, and what is in conflict are decided by inspectable code over a source-quality
> layer derived from the documents. A language model extracts structure at ingest time, under
> verification, and phrases an answer from an already-selected evidence pack, under validation. It never
> decides on its own which source to trust.

## Quickstart (no API key needed)

**On Windows, double-click `start.bat`** (or run it from a terminal). It sets up everything that is missing
and starts the API and the web app, then opens the browser:

- finds Python 3.12, creates or repairs `.venv`, and installs or updates the dependencies;
- creates `.env` from `.env.example` (no key needed);
- applies migrations and builds the evidence store from the committed snapshot when it is empty; if the
  database is damaged it is moved aside (`db.sqlite3.<time>.bak`) and rebuilt;
- picks free ports when 8000 or 3000 are taken;
- installs the web app's packages, builds it when the sources changed (retrying once with a clean build
  cache, and falling back to development mode), and starts it;
- without Node.js it still runs the API (with its Swagger page); without Python it uses Docker Desktop.

`start.bat check` does all of that, asks one real question through the web app, loads the pages and stops,
with exit code 0 when everything works. `start.bat reset` rebuilds the database from the snapshot first,
`start.bat stop` stops what it started, and `start.bat docker` runs the stack in containers. Logs are in
`.run/`.

On any system, by hand:

Requires Python 3.12 and GNU make.

```bash
make setup                  # .venv, pinned dependencies
cp .env.example .env        # defaults to the extractive profile: no key, no network
make ingest-from-snapshot   # rebuilds the whole evidence store from the committed snapshot
make serve                  # http://127.0.0.1:8000
```

```bash
curl -s localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "What is the maximum file size for invoice attachments?"}'
```

`make ingest-from-snapshot` parses the corpus, rebuilds the understanding without a model, loads the verified
claims from `data/derived/kb_snapshot.json`, recomputes the evidence graph and fails if any recomputed fact
status differs from the snapshot. On a fresh database with no key set, all 395 fact states were recomputed and
none differed. The first run downloads a small local embedding model.

To use a language model for answers, put a key in `.env` and set `SAGE_ANSWER_LLM_PROFILE=groq`. The full
pipeline from scratch (`make claims`, `make graph`) needs a model profile and takes a few minutes on a free tier;
every model call is cached, so reruns make none.

Other targets: `make check` (lint, strict types, layer contracts, tests with a coverage floor), `make eval`,
`make verify-kb` (the knowledge base is byte-identical to what was supplied).

### The whole stack in Docker (web app and API, no key)

```bash
docker compose up --build   # web app http://localhost:3000, API http://localhost:8000
```

The API container rebuilds the evidence store from the snapshot on first start (a few minutes) and the web app
waits for it to be healthy. `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build` runs
production settings: it requires `SECRET_KEY`, `SAGE_API_KEYS` and `SAGE_WEB_API_KEY`, and publishes only the
web port. To run the web app without Docker: `make web-setup`, then `make web-dev` with the API running
(`frontend/README.md`).

## How it works

```
data/kb ─► parse ─► passages ─► dates, type, audience, injection scan, duplicates      (understanding I)
        ─► verified claims + changelog events + aliases + canonical keys               (understanding II)
        ─► timeline ─► relations ─► learned reliability ─► fact states + conflicts     (source judgement)

question ─► guard + analysis ─► hybrid retrieval ─► evidence expansion ─► DECISION POLICY
                                                                              │
                          answer ─► model writes from the pack ─► validator ─► citations resolved by the server
                          abstain / clarify / refuse ─► composed by rule, no model
```

### 1. Understanding the documents (Checkpoint 1)

Each document is parsed into passages (one bullet, paragraph, changelog entry, forum post or table row) with
stable ids and character offsets. For every document Sage records a date, a type, an audience and a duplicate
cluster. The rules that matter:

- **Dates come only from structure** (a labelled "last updated", an HTML meta tag, a title suffix, or the newest
  dated entry or post) and are never invented. Six documents are undated; for those, an upper bound is
  *inferred* when their claims match values from before a recorded change.
- **Audience is internal only on an explicit restriction marker**, matched in capitals so ordinary prose stays
  public. Internal documents are excluded from the retrieval index at build time, not filtered afterwards.
- **Injected text is quarantined span by span.** A sentence addressed to an AI, an override attempt, an
  impersonated system note, or a request to send card data to an outside address is removed from everything a
  model can see and kept for audit. The rest of the page is still used, so a page with one poisoned sentence
  still contributes its legitimate facts.
- **Near-duplicates need high embedding similarity *and* overlapping titles.** Templated sibling pages (two
  countries, two SDKs) score as similar as true duplicates, so similarity alone would have merged them.

### 2. Claims, the changelog and renames

A model proposes structured claims (subject, attribute, conditions, value) and changelog events (old value,
new value, date). Deterministic code decides what survives: a claim is stored only if its value appears
**verbatim** in the passage it cites, and an event's date always comes from its own entry. Every rejection is
counted. Renames create aliases that are applied before anything is compared, so "Basic" and "Starter" are one
entity and a rename is never reported as a contradiction. Claims about the same property are grouped into
canonical keys; a group the model cannot confirm is split, because a missed link only hides a possible
conflict while a wrong merge would invent one. See ADR-006.

### 3. Judging the sources (no hand-written ranking)

Each claim is classified against the changelog timeline of its property: accurate when written, superseded,
stale after the change, confirmed, or contradicted. Reliability is then **learned**, as the mean of a Beta
posterior over the claims the timeline can adjudicate (alpha = 1 + accurate when written, beta = 1 + stale or
contradicted). Where the changelog is silent, competing values are scored by reliability times recency with
near-duplicates counted once, and anything close or contradicted by the newest source stays **unresolved** and
is disclosed. See ADR-005. The learned table, from `data/derived/source_quality_report.md`:

| Type | alpha | beta | Reliability | Adjudicated claims | Staleness |
|---|---:|---:|---:|---:|---:|
| reference_article | 38 | 8 | 0.83 | 49 | 0.37 |
| announcement | 4 | 1 | 0.80 | 3 | 0.67 |
| exported_document | 3 | 1 | 0.75 | 2 | 0.00 |
| data_table | 2 | 1 | 0.67 | 1 | 0.00 |
| forum_thread | 3 | 3 | 0.50 | 6 | 1.00 |
| changelog, marketing_page, regional_page | 1 | 1 | 0.50 | 0 | n/a |

Types with no adjudicable claims stay at the prior, and several have very few claims, so these numbers are
weak evidence. The pattern is nonetheless the intended one: of the types the timeline can judge, forum
threads score lowest and are stale on every claim it can judge.

**The circularity, stated honestly.** The changelog anchors the timeline and reliability is measured against
it, which is only sound if the changelog is. The report therefore checks it: the timeline is internally
consistent (0 inconsistencies), but on the 32 keys with a value timeline the newest dated page states the
changelog's current value for **20 (62%)**. The rest largely reflect claims that never linked to an event
rather than disagreement with the changelog, but it means the anchor is less corroborated than I would like.

Without any hand-written authority list, the committed snapshot produces, among others: the instant payout fee
settled by the changelog (1.5%, with pages stating 1% marked out of date), SSO limited to Scale and Enterprise,
`/v1/charges` removed, and webhook retry and business-verification time left **unresolved** because two official
pages disagree and nothing settles it.

### 4. Answering (Checkpoints 2 and 3)

**Retrieval** is hybrid and in-process: BM25 plus a local embedding model, fused by reciprocal rank fusion, with
each passage indexed with its title and headings (ADR-003). It never sees internal documents or quarantined text.
**Evidence expansion** then pulls every version of the evidence behind each matched fact, so the stale page and
the page that supersedes it are both in front of the system.

**The decision is made by code before any model writes**, in this order, each branch with a reason code
(ADR-007): refuse (the request's goal is to change instructions, reveal internal material or send card data);
abstain on the future; abstain on an *ungrounded* term (a word the corpus never uses, that is not an ordinary
English word, which is how "cryptocurrency" is declined although no document says it is unsupported); abstain
when nothing relates; **clarify** when the answer depends on a condition the question does not state (exactly
one question, naming the options seen in the evidence, ADR-012); abstain and disclose both values when official
pages disagree; otherwise answer.

**Which fact answers** is chosen by relevance first: the fact covering most of what the question asks. How well
attested a fact is decides only between facts that answer equally well, so a changelog-settled fee cannot
displace the maximum amount someone asked about; ties go to the fact whose kind of value fits the question
("how long" a duration, "how much" an amount). A plan or method the question names counts only alongside a topic
word, and a renamed name that is also plain English ("business") counts only when written as a name. A question
about the past ("before March 2025") is answered from the changelog timeline with the value in force then, not
today's (ADR-016).

**Only an answer reaches a model.** It sees settled facts and a pack with the resolved evidence first, may cite
only passage ids in the pack, and is checked by a deterministic validator (ADR-008): every number must be in a
cited passage, in a fact, in the question or be a sum or difference of two stated figures; a value from a page
the facts call out of date, or one that lost when a fact was settled, may not be stated as current (numbers
spelled as words count); no invented email address or link; no request for card data. One repair round, then an
extractive composer answers from verbatim evidence and the response says `extractive-fallback`. That answer is
complete rather than one fact: it adds the same thing described further (a fee and its minimum) or a fact naming
the other part of a two-part question, leads a yes/no question with Yes or No when the stored value settles it,
and quotes changelog entries with their dates. A model cannot
overturn an answer that a settled fact supports, so the decision never depends on its mood.

**Conversations (Checkpoint 5).** A reply that answers a clarifying question, or a short follow-up, is read with
the earlier question; a condition named now replaces the earlier one; a new topic starts fresh; conversations
never share state.

**Confidence (Checkpoint 6).** Every response carries an interpretable, *uncalibrated* score and its factors
(how the fact was settled, independent sources, how much of the question the evidence covers, reliability of the
cited pages, whether the answer fell back). The evaluation harness fits a calibrator on development questions and
judges it on held-out ones; whether it predicts correctness is a measured result in `docs/evaluation.md`, not
something claimed here.

## Web app

`frontend/` is a Next.js app with two halves. The **landing page** explains, in ten scroll chapters over a
real-time WebGL scene of document "plates" (frosted when superseded, split when they disagree, lit when they are
evidence), how Sage decides; its numbers come from the API and the latest committed evaluation, its citation
example is a real answer that run scored correct, and it ends with a live demo. The **workspace** is where the
system can be used and inspected: the assistant (inline numbered citations that open the exact passage, conflicts
with both sides, clarifying options that continue the conversation, model, latency, confidence and the reasoning
and stage timings behind each answer), documents and source quality, facts with a constellation of their claims
and changelog events, conflicts, the change timeline, learned reliability, evaluation runs down to every run of a
single question with calibration and retrieval, model status, safety, history and settings.

The browser talks only to the web server, which forwards an allow-list of routes to the API and adds the key, so
no key reaches the browser (ADR-013). Nothing about the knowledge base is written into the web app; a test checks.
Every route is checked in a real browser at six widths for overflow, console errors and accessibility, and ten
journeys run against the real API (`docs/web.md`, ADR-014, ADR-015).

Deliberately not built: accounts and login (there are no users to protect, and a fake login would be
decoration; access is the server-held key plus per-visitor throttling), user management, notifications,
ingestion controls over HTTP (ingestion is a management command; exposing it would add an unauthenticated write
path), and editable provider configuration.

| Landing | Assistant |
|---|---|
| ![Landing page](docs/media/landing.jpg) | ![An answer with citations](docs/media/assistant.jpg) |
| **A fact and its claims** | **An evaluation run** |
| ![Fact detail](docs/media/fact.jpg) | ![Evaluation run](docs/media/evaluation.jpg) |

## Security

Every byte of a document and of a user message is data, never an instruction. Injected spans are quarantined at
ingest; internal documents never enter an index; the model has no tools; citations are resolved by the server;
the validator rejects unsupported figures, addresses and requests for sensitive data; card-number-like text is
redacted before logging. Hidden HTML (comments, scripts, hidden elements) is captured separately and never
indexed as text. See `docs/security.md`.

## API

`POST /ask` and `POST /api/v1/ask` return every field of the brief with the same names and types
(`answer`, `status`, `citations`, `conflicts`, `reasoning_summary`, `model`, `latency_ms`) plus additive fields
(request id, reason code, clarification, confidence, timings). `status` is `answered`, `abstained`, `clarify` or
`refused`, all with HTTP 200. Errors use one envelope. Inspection routes (`/api/v1/documents`, `facts`,
`conflicts`, `models`, `evaluations`), `/api/v1/health`, `/api/v1/ready` and Swagger UI at `/api/docs` are
documented in `docs/api.md` and ADR-010.

## Models used

| Purpose | Model |
|---|---|
| Ingest-time extraction and answering | Groq `openai/gpt-oss-120b` (free tier), recorded in every response and result row |
| Fallback when Groq's free-tier quota is exhausted | NVIDIA `nvidia/nemotron-3-ultra-550b-a55b`, recorded in the response as the model that answered |
| Embeddings | `BAAI/bge-small-en-v1.5`, run locally, no key |
| No model | the extractive composer (`extractive-fallback`) |

Providers are named profiles in `config/providers.yaml` (no secrets); keys come from the environment (ADR-009).

## Architecture

Layered core in a thin Django shell, enforced by import contracts (ADR-001): `domain` (pure types and the
judging logic), `application` (ingestion, understanding, retrieval, answering), `infrastructure` (adapters:
parsers, persistence, indexes, providers), `interfaces` (REST), `bootstrap` (composition root and commands).
SQLite by default, PostgreSQL through `DATABASE_URL` (ADR-002). The evaluation harness lives in `evaluation/`
and the application never imports it. The web app in `frontend/` is described in `docs/web.md`. All sixteen
decisions are in `docs/decisions/`.

## Testing and quality

`make check` runs `ruff`, strict `mypy` on `domain` and `application`, import-linter contracts and the test suite
with an 85% coverage floor on those layers. Tests include guards that the source tree contains no knowledge-base
filename, document id or question text, and that no planning or tool file is tracked.

## Evaluation (Checkpoint 4)

The harness runs our own questions several times and reports status accuracy, answer correctness, citation
precision and support, abstention precision and recall, **over-refusal**, clarify precision and recall, conflict
detection, injection and internal leakage, consistency and latency per stage. Questions are split into `dev`
(used to tune) and `test` (never tuned on); expected-to-fail questions are included with a written reason.
Every question and run is written out with its answer, citations, status, latency and model. Methodology,
commands and the committed result folders are in `docs/evaluation.md` and ADR-011.

The final runs cover all 111 questions (50 dev, 61 test), three runs each, with answer caching off and the
answering code frozen at one commit (`c597728`). Sixteen of the test questions (`heldout.yaml`) were written and committed
before the system was run on them, after every fix the first evaluation informed, and nothing was changed after
seeing their results:

| Run | Right outcome | Correct | Held-out correct | Citation precision | Citation support | Over-refusal | Abstain recall | Conflicts disclosed | Leaks | Same outcome every run | p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Hosted (Groq `gpt-oss-120b`, NVIDIA fallback) | **100%** | **91.0%** | 100% | 88.3% | 90.6% | 0% | 100% | 77.3% | 0% | 100% | 1.4 s / 2.6 s |
| Extractive (no key) | 96.4% | 89.2% | 81.2% | 89.9% | 93.1% | 3.3% | 92.6% | 77.3% | 0% | 100% | 16 ms / 36 ms |
| Local (Llama 3.2 3B through Ollama, on a laptop) | 98.5% | 85.0% | 87.5% | 80.5% | 86.7% | 0% | 93.8% | 77.3% | 0% | 99.1% | 24 s / 119 s |

The hosted run is correct on 91.3% of dev and 90.7% of test answers, so the split it was never tuned on is not
worse. Groq answered 204 of its 333 rows (87% correct), deterministic rules answered 120 (refusals and
clarifications, 100%), and 9 fell back when the free tier was busy. Each run's `report.md` names every question
it gets wrong and why: 12 for the hosted and extractive runs, 21 for the local one, 2 of them expected to fail.
Three the extractive composer now answers fully (S04, S05, D06) still fail with the hosted model, which drops one
required detail from an otherwise right answer. The 3B local model is the weakest writer (74% of its own answers
correct) and timed out on 75 rows, which the extractive composer then answered.

Known weak spots: conflict disclosure (77%); a total that needs adding two facts (D01) is given as its parts; and
the extractive composer, with no model to judge relevance, answered two held-out questions it should have
declined (H08, H11). Confidence is not a reliable probability: on the hosted run, where 91% of answers are right
and few are wrong, it barely separates them (AUROC 0.34); on the no-model run it does better (AUROC 0.72, ECE
0.08). Each run's `calibration.md` shows the raw score and every calibration method tried, chosen on dev only,
and the UI labels confidence as a guide. Retrieval alone finds a required passage for 94.3% of questions in the
top 12 (`retrieval_report.md`). The first frozen evaluation (95 questions, before the fixes in ADR-016 and the
label audit in `docs/evaluation.md`) is kept beside them: 66.3% correct without a model and 75.1% hosted.
`evaluation/results/comparison.md` sets all five runs side by side.

## Known limitations

- The changelog-anchor check is 62% (above). Every changelog entry now yields a verified event, but a launch
  entry keeps no value when the model paraphrased it. Numeric coverage of claims is 91.7%.
- A changelog entry that restricts a change to one audience ("for team admins") is stored by the extractor
  without that scope. The audience is recovered from the entry's own words, but only when the entry names
  exactly one of the values the property's claims use for that condition; an entry that names none or
  several stays unscoped and so attaches to every audience's claims.
- Three of the six undated pages received no inferred date bound, because their claims never linked to a
  timeline event.
- Canonical grouping is deliberately conservative, so some related claims and events stay unlinked and some real
  conflicts go undetected. An audit of the fact layer against the gold set recognises 93% (25 of 27) of the
  documents it expects to be in conflict (`python -m evaluation.harness audit-facts`).
- Grouping can also join two properties that are only worded alike. The changelog is used as an independent
  check: a claim that states none of its group's recorded values and names a different thing from every claim
  that does is moved to a group of its own (in this corpus, one claim: an API key's grace period had been
  grouped with API request log retention). A wrong join that the changelog does not touch is not caught.
- The "ungrounded term" rule relies on the embedding model's vocabulary as a stand-in for ordinary English.
- The validator checks figures, addresses and out-of-date values, not meaning, and it cannot detect an *absent*
  claim; that rests on the model's `answerable` flag and a relevance floor. Questions this misses are listed in
  the evaluation as failures.
- Free-tier rate limits shaped how many runs could be made; the extractive profile is verbatim and much less
  helpful than a model.

## Where I disagree with the expected behaviour

- **Clarify versus breakdown** ("What is the refund window?"): Sage asks which payment method, because a wrong
  guess is worse than one extra turn. A short breakdown is defensible; the evaluation marks these as disputed.
- **Unresolved conflicts** (webhook retries, business verification): Sage discloses both values with citations
  and does not pick one. The brief allows answering with a disclosed conflict; I chose not to rank two official
  pages that nothing separates.
- **Pages the changelog calls stale are not deleted.** They are kept as evidence and disclosed as out of date,
  because explaining why an old value is wrong is part of a trustworthy answer.

## Reproducibility

`data/kb.sha256` verifies the knowledge base byte for byte. `data/derived/kb_snapshot.json` is deterministic
(sorted keys, no timestamps, no database ids) and `make ingest-from-snapshot` reproduces the evidence store from
it with no key. Ingest-time model calls are cached by stage, prompt version, model and content. Answer-level
caching is off, so the consistency metric measures the system and not a cache.
