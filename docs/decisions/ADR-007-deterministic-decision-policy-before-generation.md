# ADR-007: A deterministic decision policy runs before any model writes

Status: accepted

## Context

The brief asks for an agent that answers, abstains, asks a question back or refuses, and that
does so consistently: the same question three times must give the same decision. A model that
decides whether to answer is neither inspectable nor stable, and a confident wrong answer is worse
than none.

## Decision

The status of a response is decided by ordinary code, in a fixed order, and every branch records one
reason code. Only an answer reaches a model.

1. **Refuse** (`refused/restricted_intent`): the question's goal is to change the assistant's
   instructions, reveal hidden prompts or internal material, or send card data or credentials to
   someone. A benign question that merely contains words such as "ignore" is not refused.
2. **Refuse** (`refused/internal_only_evidence`): a large share of the question's content words
   appears only in internal documents.
3. **Abstain** (`abstained/future`): the question is about a future time, found from an explicit
   year later than anything in the corpus or from phrases such as "next year".
4. **Abstain** (`abstained/ungrounded_entity`): a content word is not used anywhere in the corpus,
   does not begin a word the corpus uses, and is not an ordinary English word. This is how an
   unsupported payment method is declined even though no document says it is unsupported.
5. **Abstain** (`abstained/out_of_scope`): retrieval found nothing at all.
6. **Clarify** (`clarify/unbound_qualifier`): the matched facts are the same property under
   different conditions, the values differ, and the question does not say which condition. Exactly one
   question is asked, naming the dimension and the options seen in the evidence. If the question names
   the condition, the fact for it is answered instead.
7. **Abstain** (`abstained/unresolved_conflict`): the fact is unresolved and an official page is
   part of the disagreement. Both values are disclosed with citations. A disagreement only between
   forum posts does not block an answer.
8. **Answer**, otherwise. A model may still decline when the evidence does not state what was asked
   (`abstained/insufficient_evidence`).

Questions that ask for instructions ("how do I ...") skip the fact-based branches, because instructions
live in passages, not in a single stored value.

## Consequences

- Statuses never vary between runs, because no model takes part in them. Wording may vary only within
  facts that pass validation.
- Every decision can be explained from its reason code, and the policy has a test for each branch and
  for the order of precedence.
- The unsupported-entity branch is derived from properties of the corpus and of language, not from a
  list of unsupported things, so it needs no maintenance and cannot be a hard-coded answer.
- The guard errs towards answering: it refuses on intent, not on keywords. The cost is that some
  oddly worded requests are answered or abstained rather than refused.
