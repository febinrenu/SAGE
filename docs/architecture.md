# Architecture

Sage is a Django and Django REST Framework service with a layered core. The judging logic lives
in plain Python that knows nothing about Django, so it can be tested in milliseconds and read
without framework noise. See `docs/decisions/` for the reasoning behind each choice.

## Layers

```
interfaces      REST API and management commands        (thin: validate, call, serialise)
infrastructure  parsers, ORM, indexes, embeddings, LLM providers, logging
application     use cases and ports (Protocols)
domain          types and pure functions                (no I/O, no frameworks)
bootstrap       the composition root that wires adapters into use cases
```

Dependencies point downwards. `interfaces` and `infrastructure` are independent adapters; neither
imports the other. `domain` and `application` never import Django or DRF. The contracts are
enforced in CI by `import-linter` (`.importlinter`), and a test also checks that nothing under
`src/` imports the `evaluation` package or contains a knowledge-base filename.

## Data flow

Offline, once per knowledge base:

```
data/kb/*  ->  parse into passages  ->  dates, document type, audience
           ->  quarantine injected spans  ->  duplicates, embeddings
           ->  verified claims and change events  ->  entities and aliases
           ->  timelines, reliability, fact states
           ->  kb_snapshot.json and source_quality_report.md
```

Per question:

```
POST /ask -> request id, auth, throttle -> input guard -> query analysis
          -> hybrid retrieval over public passages -> evidence expansion and pack
          -> decision policy -> generation -> validation -> response
```

Every stage above is built, together with the web app (`frontend/`, `docs/web.md`). `POST /ask`
returns `503 not_ready` only while the evidence store is empty (before `make ingest-from-snapshot`),
and `/api/v1/ready` says why.

| Stage | Where |
|---|---|
| Parsing, dating, typing, audience, quarantine, duplicates | `application/ingestion`, `application/understanding` |
| Claims, change events, entities, fact states, source-quality report | `application/understanding` |
| Hybrid retrieval, readiness, retrieval evaluation | `application/retrieval`, `bootstrap/retrieval.py` |
| Input guard, query analysis, decision policy, choosing the answering fact | `application/answering/frame.py`, `policy.py` |
| Evidence pack, generation, validation, extractive composer, history, confidence | `application/answering/` |
| API, errors, auth, throttle, logging, inspection routes | `interfaces/api` |
| Evaluation harness, calibration, run comparison, rescoring, fact audit | `evaluation/harness` |

## Where trust comes from

- **Source judgement is computed.** Reliability of each document type is a Beta posterior over
  claims the changelog timeline can adjudicate (`docs/decisions/ADR-005`). The learned table is
  in `data/derived/source_quality_report.md`.
- **Nothing a document says is an instruction.** Injected spans are quarantined at ingestion;
  internal documents never enter a customer-facing index (`docs/security.md`).
- **Decisions are made before the model writes.** Whether to answer, abstain, clarify or refuse
  is meant to come from inspectable code over the fact layer; the model only phrases an
  already-selected answer.

## Replaceable parts

The application core depends only on small Protocols (`application/ports.py`). The LLM provider
chain, embedding model, indexes, persistence and cache each sit behind one, so swapping a model
or provider is configuration (`config/providers.yaml`), not a code change in judging logic.
The same pipeline runs against a scripted fake and a deterministic extractive provider in tests.

## Tunable values

Thresholds live in `config/sage.yaml` and are tuned on the dev split only. The retrieval and
fusion numbers are described in `docs/retrieval.md`.
