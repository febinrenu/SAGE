# API

The OpenAPI schema is served at `/api/schema` and Swagger UI at `/api/docs`. This page covers
behaviour that is not obvious from the schema.

## Asking a question

`POST /ask` and `POST /api/v1/ask` are the same handler. The body is JSON with a required
`question` (1 to 1000 characters) and optional `conversation_id` and `options`.

The response always keeps the seven fields the brief names (`answer`, `status`, `citations`,
`conflicts`, `reasoning_summary`, `model`, `latency_ms`). Anything extra is additive; see
`docs/decisions/ADR-010-api-shape-additive-extension-of-the-brief.md`.

`status` is one of `answered`, `abstained`, `clarify` or `refused`. All four are valid outcomes
and return `200`. If the knowledge base has not been loaded, `/ask` returns `503` with code
`not_ready` and the reasons in `details`.

Additive fields worth knowing:

- `reason_code` names the rule that decided the outcome (for example `abstained/ungrounded_entity`).
- `clarification` holds the question and its options when `status` is `clarify`.
- `confidence` is `{score, label, calibrated, factors}`; `calibrated` says whether the score was
  fitted to observed correctness.
- `timings_ms` gives the time spent in each stage.
- `answer_segments` lists the answer sentence by sentence, each with `citation_indices` into
  `citations`, so a client can place a citation marker after the sentence it supports. It is
  `null` unless `status` is `answered`. Joining the segment texts with single spaces gives
  `answer`. A sentence whose only source was an outdated page (dropped from `citations`) keeps its
  text with no index.
- `conversation_id` is always returned; send it back to ask a follow-up in the same conversation.

`options.profile` picks the model profile for one request (a name from `config/providers.yaml`,
except `test`) when `SAGE_ALLOW_PROFILE_OVERRIDE` is true. Development settings enable it;
production settings keep it off unless the environment turns it on. An unknown profile is a `400`
whose `details.options.profile` lists the configured ones. When the override is off, the default
profile answers and `warnings` says so. The profile only changes how an answer is worded: the
decision (answer, abstain, clarify or refuse) is made before any model is called.

Each answered request also writes a trace (timings, outcome, model; the question only redacted
and hashed). Traces older than `SAGE_TRACE_RETENTION_DAYS` (30) are deleted. They feed the
aggregate activity and model-status routes, which never return question text.

## Inspection routes (read-only, public data only)

| Route | Returns |
|---|---|
| `GET /api/v1/health` | liveness, always `200` |
| `GET /api/v1/ready` | `200` when the database is migrated and the pipeline reports ready, otherwise `503` with the reasons |
| `GET /api/v1/overview` | counts over public documents (by type, dated, passages, quarantined spans, topics, last ingestion), restricted documents as a count only, and the state of the evidence (fact states by status, conflicts, the changelog check); `evidence` is `null` until the knowledge base is loaded |
| `GET /api/v1/source-quality` | the source-quality layer's judgement calls: undated documents with their inferred bound, how each date was found, duplicate clusters, uncertain document types with the rationale, the quarantine log (never the text) and the manual corrections from `data/overrides.yaml` (empty when none were made) |
| `GET /api/v1/documents` | every public document with type, dates, reliability and staleness. Filters: `type`, `dated`, `stale`, `q` |
| `GET /api/v1/documents/{doc_id}` | metadata, passages, quarantine markers (`[redacted]`) and the claims the document states, each with its role in its fact and its timeline status |
| `GET /api/v1/facts`, `GET /api/v1/facts/{key}` | fact states; the detail adds the claims by role, the relations between them (`superseded_by`, `stale_assertion`, `confirmed_by`, `contradicts`) and the changelog events behind the fact |
| `GET /api/v1/conflicts` | every detected disagreement with its values, documents, basis and resolution, unresolved first. Filter: `status=resolved|unresolved` |
| `GET /api/v1/changes` | the changelog as a timeline: verified change events, renames (aliases) and any entry that yielded no event |
| `GET /api/v1/examples` | questions to try, one per behaviour (a value that changed, one that depends on a condition, a plain lookup, something the documents do not cover, an attempt to change the instructions). They are built from the fact layer, never written for one corpus, and each is kept only when running it with no model gives the outcome it promises (`expect`). Computed once per loaded knowledge base |
| `GET /api/v1/reliability` | learned reliability (Beta posterior) by document type and by document, and the changelog anchor check |
| `GET /api/v1/activity?days=7` | aggregate usage over 1 to 30 days: questions per day by outcome, latency percentiles, models and fallback rate. Never question text or request ids |
| `GET /api/v1/conversations/{id}` | the conversation's established conditions (`bound_qualifiers`), any pending clarification, and its turns: the question as typed (redacted) and the full response, so a client can replay the thread |
| `GET /api/v1/models` | configured provider profiles. Never includes keys |
| `GET /api/v1/models/status` | per provider whether a key is configured (true or false only), the active profiles, whether a request may choose its profile, and recent outcomes per model from request traces. Makes no provider call |
| `GET /api/v1/evaluations`, `.../{run_id}` | committed evaluation runs under `evaluation/results/` |
| `GET /api/v1/evaluations/{run_id}/responses` | every question and repeat of a run as the harness wrote it. Filters: `item_id`, `status`, `level`, `split`, `failed`; `page`, `page_size` (at most 200). Gold expectations that quote restricted material are removed |
| `GET /api/v1/evaluations/{run_id}/report` | the run's written report as Markdown |
| `GET /api/v1/evaluations/{run_id}/calibration`, `.../retrieval` | the run's confidence calibration and retrieval analyses, or `null` when the run has none |

An internal document is indistinguishable from a missing one: it is absent from lists and
`404` by id. Claims that come from internal documents are not shown either.

## Errors

Every non-`200` response uses one envelope:

```json
{"error": {"code": "rate_limited", "message": "...", "request_id": "...", "details": {}}}
```

| Status | Code | When |
|---|---|---|
| 400 | `validation_error`, `invalid_json` | the body or a query parameter is invalid |
| 401 | `unauthorized` | API keys are configured and the bearer key is missing or wrong |
| 404 | `not_found`, `conversation_not_found` | unknown route, document, fact or conversation |
| 405 | `method_not_allowed` | wrong HTTP method; the `Allow` header lists the right ones |
| 413 | `payload_too_large` | the body exceeds `SAGE_MAX_BODY_BYTES` (16 KiB by default) |
| 415 | `unsupported_media_type` | the content type is not `application/json` |
| 429 | `rate_limited` | throttled; `Retry-After` says how many seconds to wait |
| 500 | `internal_error` | an unexpected failure. The message is generic; the details are in the log under the request id |
| 503 | `not_ready` | the pipeline or database is not ready; `details.reasons` lists why |

## Request ids

Send `X-Request-ID` (letters, digits, `.`, `_`, `-`, up to 64 characters) to choose the id, or
let the server generate one. It is echoed on every response and appears in every log line for
that request.

## Authentication and throttling

Authentication is off when `SAGE_API_KEYS` is empty (local runs) and required when it is set.
Send `Authorization: Bearer <key>`. Production settings refuse to start without keys.

`/ask` and every `/api/v1/` route are throttled except health and readiness. The defaults are 60
requests a minute for callers without a valid key (keyed on the client address) and 300 for each
valid key. Throttling runs before authentication so repeated bad keys are rate limited. The
limiter is in process memory: it is exact with one worker and applies per worker when several run.
The client address is the socket address; `X-Forwarded-For` is not trusted.

## CORS

No CORS headers are sent unless `SAGE_CORS_ORIGINS` lists allowed origins (comma separated).
