# ADR-004: A relational evidence graph instead of a graph database

Status: accepted

## Context

Source judgement needs a graph: claims, the changelog events that supersede or confirm them,
duplicates, and the facts resolved from them. The graph is small (a few thousand edges at most) and
its queries are one or two hops (a key, its claims, their relations).

## Decision

The graph is stored in ordinary tables with indexes: claims and change events carry a canonical key
and group, and `Relation` rows connect a claim to the event or claim it relates to with a typed edge
(superseded, stale after the change, confirmed, contradicting, duplicate). `FactState` is one
materialised row per key with its status, winning, superseded and conflicting claims and a plain-text
basis. The computation itself is pure Python over plain inputs, so it is tested without a database and
reused by the answering pipeline's in-memory read model, which keeps one source of truth.

The stored layer is also exported as a deterministic JSON snapshot and a readable report, so the graph
can be inspected and reviewed without any tool.

## Consequences

- One storage engine, no extra service, and the whole graph can be rebuilt from the snapshot.
- Multi-hop traversals would be awkward in SQL; none are needed here.
- Because the graph is derived data, it is replaced wholesale on each build instead of patched.
