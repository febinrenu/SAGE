# ADR-012: Clarify when the answer depends on a condition, and where this may be disputed

Status: accepted

## Context

For "How long do payouts take?" the brief expects a clarifying question, because the answer depends on
plan and region. The same logic applies to many questions, and for some a breakdown ("180 days for
cards, 60 for SEPA") is arguably as helpful as a question.

## Decision

Sage asks a question exactly when all of these hold: the matched facts are the same property under
different conditions; their values differ; and the question names none of those conditions. It asks one
question, naming the dimension and the options that actually appear in the evidence. If the question
names the condition (for example "on the Pro plan"), Sage answers for it. If all the values are equal,
there is nothing to ask and it answers.

The decision is made from the evidence (the variation across a condition), never from the wording of any
question.

## Where this may be disputed

A reader might prefer a short breakdown over a question for questions such as the refund window, which
varies by payment method. We chose to ask because a breakdown can be long and still miss the customer's
case, and because a wrong guess is worse than one extra turn. The evaluation lists questions of this kind
as disputed rather than counting either behaviour as the only correct one.

## Consequences

- Behaviour is predictable and explainable: a question is asked only when the evidence varies.
- A property with many conditions can lead to a question when a breakdown would have sufficed.
