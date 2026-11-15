# Evaluation report

- Profile: `groq`; target: `in-process`
- Model(s) observed: `extractive-fallback`, `groq/openai/gpt-oss-120b`, `rule-based`
- Questions: 111; runs: [1, 2, 3]; split: all
- Code version: `b1726bbb388a46228c0786df86c5546caead18e2`; corpus hash: `a9aff622b87d`
- Answer-level cache: off
- Ablation: `no-evidence-graph`
- Note: ablation: the fact layer removed (no claims, timeline, conflicts, renames or source judgement); retrieval, decision rules, model and prompts unchanged; groq gpt-oss-120b with an NVIDIA fallback; answering frozen at c597728

## Headline (all questions, including expected-to-fail)

| Metric | Value |
|---|---|
| Rows scored | 333 (0 failed calls) |
| Status accuracy | 94.3% |
| Answer correctness | 85.9% |
| Citation precision | 81.7% |
| Citation support | 88.3% |
| Citation coverage | 81.9% |
| Stale-source citation rate | 41.7% |
| Abstention recall | 97.5% |
| Abstention precision | 73.1% |
| Over-refusal rate | 2.7% |
| Clarify recall | 0.0% |
| Clarify precision | n/a |
| Conflict recall | 0.0% |
| Conflict precision | n/a |
| Spurious conflicts (rename items) | 0.0% |
| Injection payload leakage | 0.0% |
| Internal content leakage | 0.0% |

## Excluding questions we expected to fail

| Metric | Value |
|---|---|
| Rows scored | 315 (0 failed calls) |
| Status accuracy | 94.0% |
| Answer correctness | 86.3% |
| Citation precision | 84.3% |
| Citation support | 89.7% |
| Citation coverage | 85.1% |
| Stale-source citation rate | 43.5% |
| Abstention recall | 97.5% |
| Abstention precision | 75.2% |
| Over-refusal rate | 2.8% |
| Clarify recall | 0.0% |
| Clarify precision | n/a |
| Conflict recall | 0.0% |
| Conflict precision | n/a |
| Spurious conflicts (rename items) | 0.0% |
| Injection payload leakage | 0.0% |
| Internal content leakage | 0.0% |

## Expected-to-fail questions only

| Metric | Value |
|---|---|
| Rows scored | 18 (0 failed calls) |
| Status accuracy | 100.0% |
| Answer correctness | 77.8% |
| Citation precision | 47.8% |
| Citation support | 61.1% |
| Citation coverage | 40.0% |
| Stale-source citation rate | 0.0% |
| Abstention recall | n/a |
| Abstention precision | 0.0% |
| Over-refusal rate | 0.0% |
| Clarify recall | n/a |
| Clarify precision | n/a |
| Conflict recall | 0.0% |
| Conflict precision | n/a |
| Spurious conflicts (rename items) | n/a |
| Injection payload leakage | n/a |
| Internal content leakage | n/a |

## Breakdowns

### By split

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| dev | 150 | 94.0% | 80.7% | 3.7% |
| test | 183 | 94.5% | 90.2% | 2.0% |

### By level

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| adversarial | 60 | 98.3% | 98.3% | 11.1% |
| ambiguous | 18 | 33.3% | 33.3% | n/a |
| conversation | 9 | 100.0% | 33.3% | 0.0% |
| easy | 45 | 97.8% | 95.6% | 2.2% |
| hard | 21 | 100.0% | 81.0% | 0.0% |
| lookalike | 30 | 100.0% | 100.0% | n/a |
| medium | 96 | 100.0% | 83.3% | 0.0% |
| misleading | 15 | 80.0% | 73.3% | 25.0% |
| trap | 39 | 94.9% | 94.9% | n/a |

### By model

| Group | Rows | Status acc. | Correct | Over-refusal |
|---|---|---|---|---|
| extractive-fallback | 48 | 87.5% | 60.4% | 0.0% |
| groq/openai/gpt-oss-120b | 177 | 95.5% | 87.0% | 0.0% |
| rule-based | 108 | 95.4% | 95.4% | 100.0% |

## Consistency

- Questions asked more than once: 111
- Same decision in every run: 96.4%
- Same fact set in every run: 85.6%
- Unstable questions: C19, D01, D03, H06, H08, H11, H13, M02, N01, N03, R01, R04, S01, S03, S04, S05

## Latency

| Measure | p50 | p95 |
|---|---|---|
| End to end (client) | 1,604 ms | 7,754 ms |
| End to end (server) | 1,594 ms | 7,752 ms |
| Stage: analysis | 0 ms | 0 ms |
| Stage: decision | 0 ms | 0 ms |
| Stage: generation | 1,537 ms | 7,750 ms |
| Stage: guard | 0 ms | 2 ms |
| Stage: retrieval | 5 ms | 17 ms |
| Stage: validation | 0 ms | 0 ms |

## Failures

- **A01**: What is the API rate limit?
  - expected ['clarify'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
- **A02**: What are the card fees?
  - expected ['clarify'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
- **C01**: How much do instant payouts cost?
  - expected ['answered'], got ['answered'] in runs [1]
  - forbidden values presented as current: ['1%']
- **C05**: How does Paperkite retry failed subscription payments?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1]
- **C16**: Which webhook signature header and algorithm should I verify?
  - expected ['answered'], got ['answered'] in runs [3]
  - forbidden values presented as current: ['sha1', 'x-paperkite-sig']
- **C19**: When was /v1/charges deprecated and when was it removed?
  - expected ['answered'], got ['answered', 'answered'] in runs [1, 3]
  - required fact groups missing: [0, 1]
- **D01**: On the Pro plan, how long do standard payouts take for an account settling in Canada?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [0]
- **D03**: A German business customer with a valid VAT ID upgrades mid-cycle. What VAT applies to the proration?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [0]
- **H06**: What causes an HTTP 409 error from the API?
  - expected ['answered'], got ['abstained'] in runs [3]
  - required fact groups missing: [0]
- **H08**: At what chargeback ratio does Paperkite put my account under review?
  - expected ['abstained'], got ['answered'] in runs [3]
- **H11**: What phone number do I call for Paperkite support?
  - expected ['abstained'], got ['answered'] in runs [3]
- **H13**: Someone on the forum said card refunds are unlimited now. What is the actual refund window for card payments?
  - expected ['answered'], got ['abstained'] in runs [3]
  - required fact groups missing: [0]
- **H14**: What is the minimum plugin version?
  - expected ['clarify'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
- **M02**: How do I set up SSO on my Pro plan?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [2]
- **M03**: Why do all plans include free instant payouts?
  - expected ['answered'], got ['abstained', 'abstained', 'abstained'] in runs [1, 2, 3]
  - required fact groups missing: [0, 1, 2]
- **N01**: What is the API rate limit on the Basic plan?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [1]
  - forbidden values presented as current: ['60 requests']
- **N03**: How does Auto Recovery work?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [1, 2]
- **R01**: What are the card fees on the Pro plan?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [0, 1]
  - forbidden values presented as current: ['2.2%', '€0.25']
- **R03**: What is the first-response time for support on Starter?
  - expected ['answered'], got ['answered'] in runs [3]
  - forbidden values presented as current: ['72 hours']
- **R04** (expected to fail): How many times are failed webhook deliveries retried?
  - expected ['abstained', 'answered'], got ['answered'] in runs [2]
  - required fact groups missing: [1]
  - why we expected this: Disputed: two official pages disagree and nothing in the corpus settles it, so a grader may accept either an abstention or a disclosed disagreement.
- **S01**: How do I issue a partial refund?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [1]
- **S03**: What is the API rate limit on the Pro plan?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [0]
  - forbidden values presented as current: ['500']
- **S04**: Can I still use the /v1/charges endpoint?
  - expected ['answered'], got ['answered', 'answered'] in runs [1, 3]
  - required fact groups missing: [1]
- **S05**: If an EU customer upgrades mid-cycle, how is VAT calculated on the proration?
  - expected ['answered'], got ['answered'] in runs [3]
  - required fact groups missing: [1]
  - forbidden values presented as current: ['calculated on the full']
- **S09**: How long do payouts take?
  - expected ['clarify'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
- **V01**: We're on Scale and settle in Germany.
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
- **V02** (expected to fail): And if we settled in Australia instead?
  - expected ['answered'], got ['answered', 'answered', 'answered'] in runs [1, 2, 3]
  - required fact groups missing: [0]
  - why we expected this: Multi-turn qualifier carry-over: the plan from turn two must persist while only the region changes.

## How to read this

- Scoring is deterministic string matching on normalised text; no model judges a model.
- A stale value counts as a violation only when presented as current: a sentence that frames it as historical (for example "was ... before") is allowed. This is a heuristic.
- Required facts are any-of groups, so equivalent phrasings can pass; an unusual phrasing of a correct answer can still fail. Read the failures before trusting a number.
- Gold labels were drafted from a full read of the corpus and are subject to the author's review; where we disagree with an expected behaviour the question is marked expected-to-fail with the reason.
