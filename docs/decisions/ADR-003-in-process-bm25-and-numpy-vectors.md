# ADR-003: In-process BM25 and NumPy vectors instead of a vector database

Status: accepted

## Context

The corpus is about 150 small documents and a few hundred passages. Retrieval has to be exact on
terms such as endpoint paths and plan names, and tolerant of paraphrase. Evaluators should be able to
run the project without starting another service.

## Decision

Candidate generation is hybrid and runs in the application process. BM25 over the public passages
handles exact terms; a cosine search over a NumPy matrix of passage embeddings (a small local
embedding model, no key needed) handles paraphrase. The two rankings are fused by reciprocal rank
fusion, which needs no score calibration, with ties broken by passage id so ordering is deterministic.
Each passage is indexed together with its document title and heading path, because a bullet such as
"Pro: 2 business days" says nothing on its own. Only public passages ever reach the index; internal
documents and quarantined sentences are excluded at build time, not filtered afterwards.

## Consequences

- Nothing to install or operate beyond the Python environment; the index is rebuilt in seconds.
- At this size a dense search is a single matrix product, so a vector database would add moving parts
  and no measurable benefit.
- The approach does not scale to a large corpus. That is accepted and stated, not hidden.
