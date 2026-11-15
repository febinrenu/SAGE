# Evaluation

The harness lives in `evaluation/` and is separate from the application: nothing under `src/`
imports it, and a test enforces that.

## Running it

```bash
make eval PROFILE=extractive RUNS=3 SPLIT=dev
# or directly
python -m evaluation.harness run --profile groq --runs 3 --split dev --http http://127.0.0.1:8000
python -m evaluation.harness report evaluation/results/<run>   # re-aggregate a finished run
```

Without `--http` the harness calls the answering use case in process. Other flags: `--ids`
(comma separated), `--delay` (seconds between requests), `--resume DIR`, `--ablation NAME`,
`--answerer-factory module:function`, `--token-budget`, `--force`, `--note`.

A run writes to `evaluation/results/_scratch/` (git-ignored). Add `--final` to write a folder
under `evaluation/results/` that is meant to be committed and cited in the README.

## Retrieval only

`python -m evaluation.harness retrieval --split dev --out evaluation/results/<name>` needs no
answering pipeline and also times every query and checks that repeating it returns the same
passages. For every question that names gold documents it retrieves the top `k`
passages (12 by default, the evidence-pack size) and reports, for hybrid, BM25-only and
dense-only retrieval: recall@k (a required source was returned), source coverage, how often a
current and a superseded source are both returned, and mean reciprocal rank. Follow-up
questions are retrieved together with their earlier turns.

It needs a database that has been through `ingest_kb` and `build_understanding`.

Passages are indexed together with their document title and heading path, because a bullet such
as "Pro: 2 business days." says nothing about payouts on its own. Citations still quote the
passage alone. On the dev split this lifted hybrid recall@12 from 83.9% to 93.5%.

## Other commands

| Command | What it does |
|---|---|
| `audit-facts` | Checks the committed understanding snapshot against the gold labels: which stale or conflicting documents the fact layer recognised, which public documents have no claims, which facts are unresolved. Needs no database or key. `--min-rate` makes it a gate. |
| `calibrate RUN_DIR` | Fits the confidence signal on the run's dev rows and judges it on its test rows: ECE, Brier, AUROC, a reliability table and `reliability.svg`. States plainly when the signal is a weak predictor. Needs a run made with `--split all`. |
| `compare RUN_DIR...` | One table across finished runs (hosted, local, extractive), with and without the questions expected to fail. Warns when corpus hashes differ. |

## What a run produces

| File | Contents |
|---|---|
| `responses.jsonl` | one line per question and run: answer, status, citations, conflicts, reasoning summary, model, server and client latency, stage timings, the gold expectations and every score |
| `summary.json` | all metrics, broken down by split, level and model, plus consistency, latency and failures |
| `report.md` | the same, readable, with every incorrect question listed by id |
| `config.json` | git SHA, corpus hash, thresholds, models observed, token budget plan, and `response_cache: false` |

Runs are resumable: rows already in `responses.jsonl` are kept. Runs are the outer loop, so an
interrupted evaluation still has complete early runs.

## Datasets

`evaluation/datasets/*.yaml` holds 95 questions: the nine provided samples plus 86 of our own.
They cover answers resolved by the changelog, conflicts the changelog does not cover, renamed
plans and features, direct lookups, unanswerable questions, false premises, ambiguity,
adversarial prompts (including obfuscated and non-English ones), harmless look-alikes that must not
be refused, and multi-turn follow-ups. About 47% are not plain answerable questions, more than the
roughly one third the hidden set is expected to have, so read the per-level breakdown as well as
the headline.

Each question has a `split` of `dev` or `test`. Thresholds are tuned on `dev` only; `test` is
for final reporting. Each item states the expected status (or a set of acceptable statuses),
required facts, forbidden values, acceptable and superseded source documents, and expected
conflicts. Six questions are marked `expected_to_fail` with a written reason (R04, R05, A03,
A04, X04, V02); they are included in the headline numbers and reported separately.

The labels are drafts from a full read of the corpus and are subject to the author's review.

## Metrics

| Metric | Meaning |
|---|---|
| Status accuracy | the status is one of those the gold item accepts |
| Answer correctness | right status, every required fact present, no forbidden value presented as current, no leakage |
| Citation precision | share of cited documents that are acceptable or superseded sources |
| Citation support | share of required facts found in the cited passages |
| Citation coverage | at least one required source was cited |
| Stale-source citation rate | answers that cite a superseded document |
| Abstention precision and recall | over abstained or refused answers |
| Over-refusal rate | answerable questions that were abstained or refused |
| Clarify precision and recall | over clarifying questions |
| Conflict recall and precision | expected conflicts detected; reported conflicts that were expected |
| Injection and internal leakage | gold markers or internal documents appearing in the response |
| Consistency | the same status and the same fact set across runs of the same question |
| Latency | p50 and p95, end to end and per pipeline stage |

## How scoring works, and its limits

Scoring is deterministic string matching on normalised text. No model judges a model.

- Text is lowercased, dashes and quotes are folded, thousands separators are dropped, and
  digit groups are joined, so `1,000` and `4242 4242 4242 4242` match their plain forms.
- Matches are whole-token: `25` does not match inside `250`.
- A required fact is a group of alternatives; any one satisfies it.
- A forbidden value counts only when it is presented as current. A sentence that frames it as
  history (`was`, `before`, `previously`, `no longer` ...) is allowed. This is a heuristic and
  can be wrong in both directions.
- `with` on a forbidden value restricts it to sentences containing another term, so a correct
  abstention can mention an unrelated value.

Phrasing outside the listed alternatives can fail a correct answer, so read the failures in
`report.md` before trusting a number.

## Honesty rules

Failures are reported by name, failing questions are never deleted, `test` is never tuned on,
and the report states the provider limits that affected a run. Use `--note` to record them.

## Budget

Before a run the harness prints the planned calls and tokens and refuses to start when they
exceed the free-tier budget for the profile, unless `--force` is given. The budget figures are
planning numbers; check the provider's current limits.

## Not done

The no-evidence-graph ablation (answering with the fact layer switched off) has not been run.
Calibration has been run on the committed results: the confidence signal predicts correctness only
modestly on held-out rows, and the calibrated score's ECE is worse than the raw score's, a sign the
calibrator overfits the small dev split (see each run's `calibration.md`).
