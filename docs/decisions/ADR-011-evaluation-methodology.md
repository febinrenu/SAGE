# ADR-011: Evaluation methodology and the dev/test split

Status: accepted

## Context

The brief asks for a harness that runs our own questions several times and reports accuracy, citation
correctness, abstention behaviour, consistency and latency, including questions we expect to fail.

## Decision

- Questions are written as data, each with an expected status (or a set of acceptable statuses),
  required fact groups, forbidden values (stale or injected), acceptable citation documents and, where
  relevant, a written reason it is expected to fail. The harness lives outside the application and the
  application never imports it.
- Each question belongs to `dev` or `test`. Thresholds and rules are tuned on `dev` only. `test` is not
  used to tune anything and is run for the final numbers.
- Scoring is deterministic first: status, required and forbidden facts, citation support. Anything that
  would need a model to judge is secondary and labelled as such.
- Each question is run several times; consistency compares the decision and the fact set across runs.
- Every question and run is written out with the answer, citations, status, latency and model, and
  failures are listed by name. Failing questions are never deleted.
- Over-refusal is measured as its own rate, because declining an answerable question is as much a
  failure as answering an unanswerable one.

## Consequences

- The numbers are reproducible from the committed result folders.
- A question set written by the people who built the system can be optimistic; expected-to-fail
  questions and a held-out split are the guard against that.
- The free-tier limits that applied to a run are recorded with it, because they shape what could be run.
