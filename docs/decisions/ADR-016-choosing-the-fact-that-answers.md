# ADR-016: Choosing the fact that answers, and answering from history

Status: accepted

## Context

The first frozen evaluation showed that every question the system got wrong was wrong without any
model as well: the failures came from which fact was chosen and how the answer was put together, not
from model quality. Several were confident wrong answers, which the brief rates worse than abstaining:

- A better-attested fact about a *different* property of the same subject replaced the one asked
  about: the instant payout fee answered a question about the maximum amount, and a single-page fact
  hid a disagreement the evidence graph had already found.
- Every fact carrying the plan the question named ("on the Pro plan") scored as relevant, even with no
  topic word in common.
- A renamed plan's old name that is also plain English ("business") turned "business verification"
  into a question about the Scale plan.
- Ingest-time grouping joined two properties worded alike (an API key's grace period and API request
  log retention), so one inherited the other's changelog history.
- A question about the past ("before March 2025") was answered with today's value.

## Decision

1. **Relevance first, authority second.** The answering fact is the one that covers most of what the
   question asks. How well attested a fact is (settled by the changelog, consensus, single page) only
   decides between facts that answer the question equally well, within a small margin. Ties go to the
   fact whose kind of value fits the question's form: "how long" a duration, "how much" an amount or
   percentage, "how many" a count. These are properties of English question words, not of this corpus.
2. **A named condition is not a topic.** Credit for the plan or method a question names counts only when
   the fact also covers part of the question's topic. A condition listing several values ("Pro, Scale")
   carries the one named.
3. **Names are read as names.** A one-word renamed name that is also an ordinary word counts as the
   product name only when written as one: capitalised mid-sentence, with inner capitals, after "on" or
   "using", followed by the kind of thing it names ("plan", "payments"), or as a short reply.
4. **The changelog checks the grouping.** In a group whose recorded changes other claims follow, a claim
   that states none of those values *and* names a different thing from every claim that does is moved to
   a group of its own. It may then find its own history by value and a large word overlap; no other
   claim is linked that way, because common values ("2 business days") would join unrelated facts.
5. **History from the timeline.** A question put in the past tense, or asking about "before" a date, is
   answered with the value in force then, decided before any model writes. Recorded old and new values
   come first; when a dated change was stored without values, the value is what the pages that *lost* to
   the current one stated before that change. A page that pre-announced the new value is a winner, so it
   is never read as the past. A period the documents have not reached yet is answered as the present.
6. **The answer written without a model is complete.** It adds up to two settled facts: the same thing
   described further (a fee and its minimum), or a fact whose subject names part of the question the
   first does not. A yes/no question leads with Yes or No only when the stored value settles it.

7. **An API path is one word.** "/v1/charges" is kept whole as well as split, so a fact naming that path
   covers the question better than one sharing only "endpoint". Every recorded step in a path's end
   (deprecated, then removed) is quoted, even one stored under a fact retrieval did not return.
8. **Yes or no follows the plans a fact lists.** "Available" on Scale and Enterprise answers "no" for Pro;
   a negative value about other plans answers nothing. A statement with a confirming tag ("..., right?")
   is a yes/no question. The words naming a condition ("Starter plan") are not topic, either for the
   leading fact or for a companion.
9. **Quoted passages favour sources that have earned it.** When no fact answers and passages are quoted,
   a kind of page the timeline has shown wrong at least half the time (on three or more adjudicated
   claims) is quoted after other pages among the best four; a passage that only repeats a title is
   skipped; steps from one page keep the page's order. A default is given with its maximum from the
   same page.

## Consequences

- On the frozen question set with no model, answers judged correct rose from 66.3% to 78.9% and right
  decisions from 95.8% to 97.9%, with no question regressing. Because these fixes were informed by the
  frozen run's failures on both splits, the test split is no longer blind; the frozen runs stay
  committed as the held-out result, and a set of new questions is written and committed before the
  final runs, so those runs include questions no fix was tuned on.
- Rules 7 to 9 came after the label audit (docs/evaluation.md). Against the audited labels, no-model
  correctness rose from 85.3% to 90.5% (D03, D06, S04, S05, X19 fixed), with no question regressing.
  They also stop a confident wrong "Yes" to "Does the Pro plan include live chat?".
- Every rule above is tested on an invented product, and each test was checked to fail without its rule.
- Known gaps: two official pages that disagree but were never grouped as one property (webhook retries)
  are not detected as a conflict; a total that needs adding two facts (a plan's payout time plus a
  regional delay) is given as its parts, not summed.
