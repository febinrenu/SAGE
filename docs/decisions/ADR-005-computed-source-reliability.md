# ADR-005: Computed source reliability instead of a fixed authority ladder

Status: accepted

## Context

The brief forbids "a hand-written list of which document wins". Yet the knowledge base contradicts
itself: pages are copied, renamed and half-updated, and nothing says which one to trust. Source
judgement has to come from analysing the documents.

A fixed ranking (for example "changelog beats reference pages beat forum posts") would be exactly
the forbidden list, and it would also be wrong in this corpus: a forum post written after a change
can still repeat the old value, and a reference page dated before a change can too.

## Decision

Document type is only a descriptive label inferred from structure. How far a document, or a kind
of document, can be trusted is estimated from how often its claims agree with a timeline built
from the changelog.

1. Every dated changelog entry becomes one or more change events with an old and a new value.
2. Each claim is classified against the timeline of its property: accurate when written,
   superseded (it states an old value but was written before the change, or is undated), stale
   after the change (written after the change but still states the old value), confirmed (states
   the current value) or contradicted (matches no value the timeline ever held).
3. Reliability is the mean of a Beta posterior, with alpha = 1 + claims that were accurate when
   written and beta = 1 + claims that were stale or contradicted. It is computed per document and
   per document type. With too little evidence a document falls back to its type, and a type falls
   back to the prior.
4. Staleness is the share of a document's adjudicable claims that state an outdated value.
5. Where the changelog is silent, competing values are scored by reliability times recency, with
   near-duplicate documents counted once. A clear winner that the most recent dated source also
   states is resolved. Anything else stays explicitly unresolved and both values are disclosed.

The learned table is printed in `data/derived/source_quality_report.md`.

## The circularity, stated honestly

The changelog is trusted as the anchor, and reliability is then measured against it. That is only
sound if the changelog is itself reliable, so the report checks it two ways: the timeline must be
internally consistent (each event's old value equals the previous event's new value), and the newest
dated pages must agree with the changelog's current value. Both numbers are reported, including
when they are unflattering.

## Consequences

- No document name, plan name or value appears in the judging code, and a guard test enforces it.
- Replacing one document, or adding a changelog entry, changes the outcome without a code change.
- Reliability numbers are only as good as claim extraction, which is why extraction is verified
  (ADR-006) and its coverage is reported.
- A key with few claims has a weak reliability estimate. This is reported rather than hidden.

## Alternatives considered

- A hand-written authority ladder: forbidden by the brief and wrong for stale-but-recent pages.
- Recency alone: wrong whenever a later page repeats an old value.
- Asking a model which source to trust: not inspectable, not reproducible, and exactly the
  judgement the system is supposed to own.
