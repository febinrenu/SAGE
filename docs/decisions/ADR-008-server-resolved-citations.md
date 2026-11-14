# ADR-008: Citations are resolved by the server, and answers are validated

Status: accepted

## Context

A citation is only worth something if it points at text that really supports the claim. If a model
writes the quoted passage, it can quote something that does not exist or paraphrase it until it
fits.

## Decision

- **The model never writes a passage.** It may reference only passage ids that are in the evidence
  pack it was given. The server resolves each id to the verbatim passage text, with document id,
  title, type and date, and puts that in the response.
- **Every sentence must cite.** An answered response with an uncited sentence is invalid.
- **A deterministic validator checks each sentence against what it cites.**
  - Every cited id must be in the pack.
  - Every number must appear in a cited passage, in a settled fact, in the question, or be the year,
    month or day of a cited passage's own date.
  - A value from a page the facts call out of date may not be stated as current unless the sentence
    frames it as history.
  - No email address or link may appear unless a cited passage contains it.
  - No sentence may ask for card data or credentials.
- **One repair round, then fall back.** A failed answer is returned to the model once with the list
  of failed checks. If it fails again the extractive composer answers from verbatim evidence, and the
  response's `model` field says `extractive-fallback`.
- **Disclosure.** When facts were settled from the changelog or by comparing sources, the response
  lists the conflicting documents and how it was resolved.

## Consequences

- A citation cannot be fabricated by construction, and an unsupported number cannot reach a user.
- The validator cannot detect a claim that is *absent*: whether the evidence states what was asked is
  decided by the model's `answerable` flag and by a relevance floor on how much of the question the
  evidence covers. Both are reported in the evaluation, and the cases they miss are listed.
- The validator checks figures, addresses and out-of-date values, not meaning. A fluent sentence that
  cites a passage and uses its numbers wrongly would pass; evaluation scores catch that, not the code.
