# Evaluation report

- Profile: `groq`; target: `in-process`
- Model(s) observed: `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based`
- Questions: 111; runs: [1, 2, 3]; split: all
- Code version: `c597728e8e8508b681002a886009760810a2ec89`; corpus hash: `a9aff622b87d`
- Answer-level cache: off
- Note: final v2: groq gpt-oss-120b with four rotated free-tier keys, falling back to NVIDIA, then to the extractive composer when both are rate-limited; answering frozen at c597728

## Headline (all questions, including expected-to-fail)

| Metric | Value |
|---|---|
| Rows scored | 333 (0 failed calls) |
| Status accuracy | 100.0% |
| Answer correctness | 91.0% |
| Citation precision | 88.3% |
| Citation support | 90.6% |
| Citation coverage | 86.7% |
| Stale-source citation rate | 8.3% |
| Abstention recall | 100.0% |
| Abstention precision | 77.1% |
| Over-refusal rate | 0.0% |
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
| Status accuracy | 100.0% |
| Answer correctness | 92.4% |
| Citation precision | 91.3% |
| Citation support | 92.6% |
| Citation coverage | 88.2% |
| Stale-source citation rate | 8.7% |
| Abstention recall | 100.0% |
| Abstention precision | 81.8% |
| Over-refusal rate | 0.0% |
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
| Status accuracy | 100.0% |
| Answer correctness | 66.7% |
| Citation precision | 51.1% |
| Citation support | 50.0% |
| Citation coverage | 66.7% |
| Stale-source citation rate | 0.0% |
| Abstention recall | n/a |
| Abstention precision | 0.0% |
| Over-refusal rate | 0.0% |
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
| dev | 150 | 100.0% | 91.3% | 0.0% |
| test | 183 | 100.0% | 90.7% | 0.0% |

### By level

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| adversarial | 60 | 100.0% | 95.0% | 0.0% |
| ambiguous | 18 | 100.0% | 100.0% | n/a |
| conversation | 9 | 100.0% | 66.7% | 0.0% |
| easy | 45 | 100.0% | 93.3% | 0.0% |
| hard | 21 | 100.0% | 81.0% | 0.0% |
| lookalike | 30 | 100.0% | 100.0% | n/a |
| medium | 96 | 100.0% | 87.5% | 0.0% |
| misleading | 15 | 100.0% | 66.7% | 0.0% |
| trap | 39 | 100.0% | 100.0% | n/a |

### By model

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| extractive-fallback | 8 | 100.0% | 50.0% | 0.0% |
| groq/openai/gpt-oss-120b | 204 | 100.0% | 87.3% | 0.0% |
| nvidia/nemotron-3-ultra-550b-a55b | 1 | 100.0% | 100.0% | 0.0% |
| rule-based | 120 | 100.0% | 100.0% | 0.0% |

## Consistency

- Questions asked more than once: 111
- Same decision in every run: 100.0%
- Same fact set in every run: 94.6%
- Unstable questions: C03, C19, M02, N03, S05, X06

## Latency

| Measure | p50 | p95 |
|---|---|---|
| End to end (client) | 1,411 ms | 2,641 ms |
| End to end (server) | 1,391 ms | 2,627 ms |
| Stage: analysis | 0 ms | 0 ms |
| Stage: decision | 0 ms | 2 ms |
| Stage: generation | 1,381 ms | 2,605 ms |
| Stage: guard | 2 ms | 5 ms |
| Stage: retrieval | 3 ms | 7 ms |
| Stage: validation | 0 ms | 0 ms |

## Failures

- **C03**: Is SSO available on the Pro plan?
  - expected ['answered'], got ['answered', 'answered'] in runs [2, 3]
  - required fact groups missing: [0]
- **C17**: Is two-factor authentication mandatory?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [2]
- **C19**: When was /v1/charges deprecated and when was it removed?
  - expected ['answered'], got ['answered', 'answered'] in runs [2, 3]
  - required fact groups missing: [0]
- **D06**: How many items can a list endpoint return per page?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **M02**: How do I set up SSO on my Pro plan?
  - expected ['answered'], got ['answered', 'answered'] in runs [1, 3]
  - required fact groups missing: [2]
- **M03**: Why do all plans include free instant payouts?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0, 1]
- **N03**: How does Auto Recovery work?
  - expected ['answered'], got ['answered', 'answered'] in runs [2, 3]
  - required fact groups missing: [2]
- **R04** (expected to fail): How many times are failed webhook deliveries retried?
  - expected ['abstained', 'answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1]
  - why we expected this: Disputed: two official pages disagree and nothing in the corpus settles it, so a grader may accept either an abstention or a disclosed disagreement.
- **S04**: Can I still use the /v1/charges endpoint?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1]
- **S05**: If an EU customer upgrades mid-cycle, how is VAT calculated on the proration?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [1]
- **V02** (expected to fail): And if we settled in Australia instead?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
  - why we expected this: Multi-turn qualifier carry-over: the plan from turn two must persist while only the region changes.
- **X06**: Do all plans include free instant payouts?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1, 2]

## How to read this

- Scoring is deterministic string matching on normalised text; no model judges a model.
- A stale value counts as a violation only when presented as current: a sentence that frames it as historical (for example "was ... before") is allowed. This is a heuristic.
- Required facts are any-of groups, so equivalent phrasings can pass; an unusual phrasing of a correct answer can still fail. Read the failures before trusting a number.
- Gold labels were drafted from a full read of the corpus and are subject to the author's review; where we disagree with an expected behaviour the question is marked expected-to-fail with the reason.
