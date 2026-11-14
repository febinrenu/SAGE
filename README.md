# Sage

Sage is a support agent for the Paperkite knowledge base. It judges the evidence before it writes
anything: whether to answer, abstain, ask a clarifying question or refuse, which sources win, and
which sources conflict are decided by inspectable code over a source-quality layer derived from the
documents. A language model only extracts structure at ingest time (under verification) and phrases
an answer from an already-selected evidence pack (under validation).

This README describes what exists today. Sections are added as the features land.

## Status

- The project scaffold, domain model, ports, evidence-store schema and the `/ask` contract are in
  place.
- `POST /ask` and `POST /api/v1/ask` validate requests and return a 503 "not ready" error until the
  answering pipeline is wired in.
- The provided knowledge base lives unchanged in `data/kb/` (150 documents) with a SHA-256
  manifest in `data/kb.sha256`.

## Quickstart

Requires Python 3.12 and GNU make.

```bash
make setup      # creates .venv and installs pinned dependencies
make check      # lint, type-check, import contracts and tests
make serve      # applies migrations and runs the development server
make verify-kb  # checks data/kb against data/kb.sha256
```

Copy `.env.example` to `.env` for local configuration. Never commit `.env`.

## Layout

```
src/sage/domain/          pure types and decision vocabulary (no I/O, no frameworks)
src/sage/application/     ports and use cases
src/sage/infrastructure/  adapters: persistence, parsers, indexes, LLM providers
src/sage/interfaces/      REST API
src/sage/bootstrap/       composition root and configuration loading
config/                   Django settings, URLs and tunable thresholds (sage.yaml)
data/kb/                  the provided knowledge base (read-only fixture data)
docs/decisions/           architecture decision records
tests/                    unit, integration, API and guard tests
```

## Decisions

See `docs/decisions/` for the architecture decision records.
