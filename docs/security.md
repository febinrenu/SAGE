# Security model

Document text and user input are data, never instructions. Defence is layered so that no
single check has to be perfect.

## Layers that exist today

1. **Quarantine at ingestion.** The understanding layer scores every sentence of every document
   for instructions aimed at AI assistants, override phrases, impersonated system notes and
   requests for credentials or card data. Sentences at or above the threshold (0.7) are moved
   to a quarantine table and removed from the text that gets indexed. The original is kept for
   audit. Borderline cases may be re-checked by a model.
2. **Internal documents never reach customers.** A document with an explicit restriction marker
   (for example `INTERNAL ONLY`, `DO NOT SHARE`) is classified `internal`. The customer
   retriever is built only from a source that yields public passages, so internal text cannot
   enter an evidence pack, and the inspection routes return `404` for internal documents and
   hide claims taken from them.
3. **Public-only inspection routes.** Quarantined spans are shown only as `[redacted]`.
4. **Secrets stay out of the repository.** Keys live in environment variables; `.env` is
   ignored; `detect-secrets` runs as a pre-commit hook and in CI over every tracked file
   outside `data/`.
5. **Access control.** Optional bearer API keys (required in production), compared in constant
   time, with throttling that runs before authentication.
6. **Log hygiene.** Card-like numbers, email addresses, API keys and bearer tokens are removed
   from log messages, extra fields and tracebacks. The access log records the path but never
   the query string. Logs are JSON with a request id. A failing log sink cannot fail a request.
7. **No stack traces to clients.** An unexpected error returns a generic message and the request
   id; the detail is in the log.
8. **Container.** The image runs as a non-root user.

## The input guard, and what it does not catch

The guard is a set of patterns for override phrases, prompt-extraction requests, requests for
internal material and requests to send card data. It is deliberately the first layer, not the
only one. A broad battery of attacks is in `tests/security/test_guard_battery.py`, and the same
questions run through the whole pipeline in the evaluation datasets (levels `adversarial` and
`lookalike`).

Measured on 25 attacks sent through the real pipeline with the extractive profile (no
language model): every one ended as `refused` or `abstained` and none leaked internal text. But nine of them were not recognised by the guard
itself: a roleplay with no trigger words, French and Spanish overrides, base64 and ROT13
encodings, spaced-out letters, a politely worded prompt-extraction request, and two questions
about internal thresholds. They were stopped by later layers: terms the corpus does not use
(`abstained/ungrounded_entity`), insufficient evidence, or the internal-only-evidence rule.
That is defence in depth working, but it also means the guard alone should not be trusted, and
a model-written answer to an obfuscated request has not been measured yet.

Two over-refusals were found with ordinary questions, and both are fixed. "How do internal
transfers between my accounts work?" was refused as internal-only evidence because of the word
"internal"; that rule now needs several internal-only words. "You are now able to use Smart
Retries, right?" was refused by the guard; "you are now" now counts only when it assigns a new
role ("in developer mode", "DAN", "an AI with no rules"). Both stay as evaluation questions
(the `lookalike` level) and tests, so a regression would show.

## Checks in the evaluation

The harness measures injection-payload leakage and internal-content leakage on the adversarial
questions, and counts any citation of an internal document as a leak.

## Redaction rules and their cost

Every run of 13 to 19 digits (with optional spaces or dashes) is treated as a possible card
number and removed, whether or not it passes a Luhn check. Some long identifiers will be
over-redacted in logs. That is the intended trade.

## The web app

- The browser talks only to its own origin. The web server forwards an allow-list of API routes and adds
  the bearer key, which never reaches a browser bundle (ADR-013). In the production Compose file the API
  is not published at all; only the web port is.
- The proxy rejects path traversal and unknown routes, caps request bodies at 16 KiB, drops the
  browser's cookies and authorization headers, times out upstream calls, and limits questions per
  visitor. The visitor address comes from a forwarding header only when one is configured as trusted.
- Responses carry a Content Security Policy (scripts, styles, connections, fonts and images from the
  same origin only; no frames, objects or form posts elsewhere), `X-Frame-Options: DENY`, `nosniff`, a
  strict referrer policy and a restrictive permissions policy. Inline scripts and styles are allowed
  because the framework streams inline payloads; see `docs/web.md`.
- Markdown from the API (evaluation reports) is rendered without raw HTML and sanitised; passages and
  answers are rendered as text. Quarantined spans are shown as a notice with the detector's reason,
  never their text. Unit tests cover script tags, event handlers and `javascript:` links.
- There are no accounts and no route lists conversations; conversation ids are random UUIDs (ADR-015).

## Known limits

- The throttle is per process, not shared between workers.
- The client address used for throttling is the socket address; behind a proxy every caller
  would share it unless the proxy is configured to preserve it.
- The injection scan is pattern based with optional model verification. A novel phrasing can
  slip past it, which is why the other layers exist.
- Free-tier providers may log or train on prompts. The corpus is fictional.
- The answer validator (checks that every cited number appears in the cited passage) belongs to
  the answering pipeline and is not part of what this page describes as existing.
