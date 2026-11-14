# ADR-009: A provider abstraction with retries, limits, a breaker and a fallback chain

Status: accepted

## Context

The brief allows any free model and asks that the one used be recorded. Free tiers have tight rate and
token limits and models are retired, so the application must not depend on one provider, and an outage
must not take the system down.

## Decision

The application depends only on an `LLMProvider` protocol (typed request and response, schema-validated
structured output) and on a small `StructuredGenerator` port built on it. Providers are named profiles in
a committed configuration file that holds no secrets; keys come from environment variables named there.
A profile is a chain of providers wrapped with retry on rate limits and server errors (honouring
`Retry-After`), a rate limiter, a circuit breaker and instrumentation, ending in an extractive provider
that needs no model. The exact provider and model of every response are recorded in the response and
in every evaluation row.

Ingest-time calls and answering use separate profiles, and the ingest calls are cached by stage, prompt
version, model and content, so a rerun makes no model calls.

## Consequences

- Swapping a model is a configuration change; ingestion, retrieval, decisions and validation do not
  change.
- The system always answers: with no model it uses the extractive composer, and says so.
- The extractive composer is deliberately simple. Its answers are verbatim and less helpful than a
  model's, and the evaluation reports both side by side.
