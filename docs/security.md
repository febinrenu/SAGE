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

## Checks in the evaluation

The harness measures injection-payload leakage and internal-content leakage on the adversarial
questions, and counts any citation of an internal document as a leak.

## Redaction rules and their cost

Every run of 13 to 19 digits (with optional spaces or dashes) is treated as a possible card
number and removed, whether or not it passes a Luhn check. Some long identifiers will be
over-redacted in logs. That is the intended trade.

## Known limits

- The throttle is per process, not shared between workers.
- The client address used for throttling is the socket address; behind a proxy every caller
  would share it unless the proxy is configured to preserve it.
- The injection scan is pattern based with optional model verification. A novel phrasing can
  slip past it, which is why the other layers exist.
- Free-tier providers may log or train on prompts. The corpus is fictional.
- The answer validator (checks that every cited number appears in the cited passage) belongs to
  the answering pipeline and is not part of what this page describes as existing.
