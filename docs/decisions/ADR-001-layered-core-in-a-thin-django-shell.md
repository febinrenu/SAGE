# ADR-001: Django and DRF with a layered, ports-and-adapters core

Status: accepted

## Context

The assignment requires Python and Django with a REST API, and says the design of how the system
judges sources, decides to abstain and checks its own answers must be our own. Those decisions are
the part evaluators will read, so they need to be easy to find, easy to test and independent of any
framework.

## Decision

The code is split into layers inside `src/sage/`:

- `domain/`: dataclasses, enums and pure functions. No I/O, no framework imports. This is where
  source judgement, resolution and the decision policy live.
- `application/`: use cases that orchestrate the domain through ports (`typing.Protocol`).
- `infrastructure/`: adapters (parsers, ORM repositories, indexes, embedder, LLM providers).
- `interfaces/`: the DRF API and management commands. Views validate, call a use case and serialise.
- `bootstrap/`: the single composition root that wires adapters into use cases.

The dependency rule is enforced by import-linter: `bootstrap` may import everything, `interfaces`
and `infrastructure` are independent adapters that may import `application` and `domain`,
`application` may import only `domain`, and `domain` imports nothing from the project. A second
contract forbids `domain` and `application` from importing Django or DRF.

The interface layer receives its use case by injection from the project URLconf, so it never
imports the composition root.

## Consequences

- Judgement logic is unit-testable in milliseconds with no database or network.
- Swapping an LLM provider, index or parser never touches ingestion, retrieval, decision or
  validation code.
- There is some ceremony (ports, a container) for a small system. It is acceptable because every
  port has at least two implementations or a test seam (real and fake or extractive).
- Domain vocabulary (claim, change event, fact state, evidence pack, decision) is used without
  aggregates or domain events, because the domain is small and read-mostly.

## Alternatives considered

- Everything inside Django apps: faster to start, but the judgement logic would be entangled with
  the ORM and hard to show as our own design.
- LangChain or LlamaIndex: allowed, but the pipeline is small and typed hand-written components are
  clearer to defend.
