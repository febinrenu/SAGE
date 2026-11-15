# Run comparison

## Excluding questions expected to fail

| Run | Model | Runs | Questions | Status acc. | Correct | Cite prec. | Cite support | Over-refusal | Abstain recall | Conflict recall | Injection leak | Internal leak | Same status | p50 | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261114T192938Z_extractive | `extractive-fallback`, `rule-based` | 3 | 95 | 96.6% | 67.4% | 79.9% | 74.4% | 0.0% | 100.0% | 75.0% | n/a | 0.0% | 100.0% | 8 ms | 23 ms |
| 20261114T192953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 95 | 97.8% | 76.8% | 85.6% | 83.9% | 0.0% | 100.0% | 75.0% | n/a | 0.0% | 98.9% | 1,258 ms | 21,179 ms |

## All questions

| Run | Model | Runs | Questions | Status acc. | Correct | Cite prec. | Cite support | Over-refusal | Abstain recall | Conflict recall | Injection leak | Internal leak | Same status | p50 | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261114T192938Z_extractive | `extractive-fallback`, `rule-based` | 3 | 95 | 95.8% | 66.3% | 78.2% | 72.4% | 2.0% | 100.0% | 68.2% | n/a | 0.0% | 100.0% | 8 ms | 23 ms |
| 20261114T192953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 95 | 96.8% | 75.1% | 83.0% | 81.6% | 2.0% | 100.0% | 68.2% | n/a | 0.0% | 98.9% | 1,258 ms | 21,179 ms |

Runs are only comparable when they used the same questions, split and corpus. Check the code version and corpus hash in each run's `config.json`.
