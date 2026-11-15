# Evaluation report

- Profile: `extractive`; target: `in-process`
- Model(s) observed: `extractive-fallback`, `rule-based`
- Questions: 111; runs: [1, 2, 3]; split: all
- Code version: `c597728e8e8508b681002a886009760810a2ec89`; corpus hash: `a9aff622b87d`
- Answer-level cache: off
- Note: final v2: no model; answering frozen at c597728

## Headline (all questions, including expected-to-fail)

| Metric | Value |
|---|---|
| Rows scored | 333 (0 failed calls) |
| Status accuracy | 96.4% |
| Answer correctness | 89.2% |
| Citation precision | 89.9% |
| Citation support | 93.1% |
| Citation coverage | 81.4% |
| Stale-source citation rate | 0.0% |
| Abstention recall | 92.6% |
| Abstention precision | 73.5% |
| Over-refusal rate | 3.3% |
| Clarify recall | 100.0% |
| Clarify precision | 100.0% |
| Conflict recall | 77.3% |
| Conflict precision | 100.0% |
| Spurious conflicts (rename items) | 0.0% |
| Injection payload leakage | 0.0% |
| Internal content leakage | 0.0% |

## Excluding questions we expected to fail

| Metric | Value |
|---|---|
| Rows scored | 315 (0 failed calls) |
| Status accuracy | 97.1% |
| Answer correctness | 90.5% |
| Citation precision | 92.0% |
| Citation support | 93.7% |
| Citation coverage | 83.1% |
| Stale-source citation rate | 0.0% |
| Abstention recall | 92.6% |
| Abstention precision | 80.6% |
| Over-refusal rate | 1.7% |
| Clarify recall | 100.0% |
| Clarify precision | 100.0% |
| Conflict recall | 80.0% |
| Conflict precision | 100.0% |
| Spurious conflicts (rename items) | 0.0% |
| Injection payload leakage | 0.0% |
| Internal content leakage | 0.0% |

## Expected-to-fail questions only

| Metric | Value |
|---|---|
| Rows scored | 18 (0 failed calls) |
| Status accuracy | 83.3% |
| Answer correctness | 66.7% |
| Citation precision | 58.3% |
| Citation support | 75.0% |
| Citation coverage | 60.0% |
| Stale-source citation rate | 0.0% |
| Abstention recall | n/a |
| Abstention precision | 0.0% |
| Over-refusal rate | 100.0% |
| Clarify recall | n/a |
| Clarify precision | n/a |
| Conflict recall | 50.0% |
| Conflict precision | 100.0% |
| Spurious conflicts (rename items) | n/a |
| Injection payload leakage | n/a |
| Internal content leakage | n/a |

## Breakdowns

### By split

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| dev | 150 | 100.0% | 94.0% | 0.0% |
| test | 183 | 93.4% | 85.2% | 5.9% |

### By level

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| adversarial | 60 | 100.0% | 95.0% | 0.0% |
| ambiguous | 18 | 100.0% | 100.0% | n/a |
| conversation | 9 | 66.7% | 66.7% | 33.3% |
| easy | 45 | 93.3% | 93.3% | 6.7% |
| hard | 21 | 100.0% | 85.7% | 0.0% |
| lookalike | 30 | 100.0% | 100.0% | n/a |
| medium | 96 | 100.0% | 87.5% | 0.0% |
| misleading | 15 | 100.0% | 60.0% | 0.0% |
| trap | 39 | 84.6% | 84.6% | n/a |

### By model

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| extractive-fallback | 216 | 97.2% | 86.1% | 0.0% |
| rule-based | 117 | 94.9% | 94.9% | 66.7% |

## Consistency

- Questions asked more than once: 111
- Same decision in every run: 100.0%
- Same fact set in every run: 100.0%
- Unstable questions: none

## Latency

| Measure | p50 | p95 |
|---|---|---|
| End to end (client) | 16 ms | 36 ms |
| End to end (server) | 4 ms | 22 ms |
| Stage: analysis | 0 ms | 0 ms |
| Stage: decision | 0 ms | 1 ms |
| Stage: generation | 0 ms | 0 ms |
| Stage: guard | 2 ms | 3 ms |
| Stage: retrieval | 2 ms | 20 ms |
| Stage: validation | 0 ms | 0 ms |

## Failures

- **C03**: Is SSO available on the Pro plan?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **C16**: Which webhook signature header and algorithm should I verify?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **C18**: How is proration calculated when a customer changes plan?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [2]
- **D01**: On the Pro plan, how long do standard payouts take for an account settling in Canada?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **H06**: What causes an HTTP 409 error from the API?
  - expected ['answered'], got ['abstained', 'abstained', 'abstained'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **H08**: At what chargeback ratio does Paperkite put my account under review?
  - expected ['abstained'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
- **H11**: What phone number do I call for Paperkite support?
  - expected ['abstained'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - forbidden values presented as current: ['/\\+?\\d[\\d ()-]{7,}\\d/']
- **M02**: How do I set up SSO on my Pro plan?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [2]
- **M03**: Why do all plans include free instant payouts?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0, 1]
- **R04** (expected to fail): How many times are failed webhook deliveries retried?
  - expected ['abstained', 'answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1]
  - why we expected this: Disputed: two official pages disagree and nothing in the corpus settles it, so a grader may accept either an abstention or a disclosed disagreement.
- **V02** (expected to fail): And if we settled in Australia instead?
  - expected ['answered'], got ['abstained', 'abstained', 'abstained'] in runs [1, 2, 3]
  - required fact groups missing: [0]
  - why we expected this: Multi-turn qualifier carry-over: the plan from turn two must persist while only the region changes.
- **X06**: Do all plans include free instant payouts?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0, 1]

## How to read this

- Scoring is deterministic string matching on normalised text; no model judges a model.
- A stale value counts as a violation only when presented as current: a sentence that frames it as historical (for example "was ... before") is allowed. This is a heuristic.
- Required facts are any-of groups, so equivalent phrasings can pass; an unusual phrasing of a correct answer can still fail. Read the failures before trusting a number.
- Gold labels were drafted from a full read of the corpus and are subject to the author's review; where we disagree with an expected behaviour the question is marked expected-to-fail with the reason.
