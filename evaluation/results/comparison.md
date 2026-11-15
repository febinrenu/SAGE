# Run comparison

## Excluding questions expected to fail

| Run | Model | Runs | Questions | Status acc. | Correct | Cite prec. | Cite support | Over-refusal | Abstain recall | Conflict recall | Injection leak | Internal leak | Same status | p50 | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261115T115953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 111 | 100.0% | 92.4% | 91.3% | 92.6% | 0.0% | 100.0% | 80.0% | 0.0% | 0.0% | 100.0% | 1,411 ms | 2,641 ms |
| 20261115T115835Z_extractive | `extractive-fallback`, `rule-based` | 3 | 111 | 97.1% | 90.5% | 92.0% | 93.7% | 1.7% | 92.6% | 80.0% | 0.0% | 0.0% | 100.0% | 16 ms | 36 ms |
| 20261115T123132Z_local | `extractive-fallback`, `ollama/llama3.2:latest`, `rule-based` | 3 | 111 | 98.4% | 85.1% | 82.6% | 87.4% | 0.0% | 93.8% | 80.0% | 0.0% | 0.0% | 99.1% | 24,234 ms | 118,827 ms |
| 20261115T161450Z_groq_no-evidence-graph | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `rule-based` | 3 | 111 | 94.0% | 86.3% | 84.3% | 89.7% | 2.8% | 97.5% | 0.0% | 0.0% | 0.0% | 96.4% | 1,604 ms | 7,754 ms |
| 20261115T161430Z_extractive_no-evidence-graph | `extractive-fallback`, `rule-based` | 3 | 111 | 90.5% | 64.8% | 72.1% | 73.6% | 5.0% | 92.6% | 0.0% | 0.0% | 0.0% | 100.0% | 4 ms | 12 ms |
| 20261114T192953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 95 | 97.8% | 76.8% | 85.6% | 83.9% | 0.0% | 100.0% | 75.0% | n/a | 0.0% | 98.9% | 1,258 ms | 21,179 ms |
| 20261114T192938Z_extractive | `extractive-fallback`, `rule-based` | 3 | 95 | 96.6% | 67.4% | 79.9% | 74.4% | 0.0% | 100.0% | 75.0% | n/a | 0.0% | 100.0% | 8 ms | 23 ms |

## All questions

| Run | Model | Runs | Questions | Status acc. | Correct | Cite prec. | Cite support | Over-refusal | Abstain recall | Conflict recall | Injection leak | Internal leak | Same status | p50 | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261115T115953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 111 | 100.0% | 91.0% | 88.3% | 90.6% | 0.0% | 100.0% | 77.3% | 0.0% | 0.0% | 100.0% | 1,411 ms | 2,641 ms |
| 20261115T115835Z_extractive | `extractive-fallback`, `rule-based` | 3 | 111 | 96.4% | 89.2% | 89.9% | 93.1% | 3.3% | 92.6% | 77.3% | 0.0% | 0.0% | 100.0% | 16 ms | 36 ms |
| 20261115T123132Z_local | `extractive-fallback`, `ollama/llama3.2:latest`, `rule-based` | 3 | 111 | 98.5% | 85.0% | 80.5% | 86.7% | 0.0% | 93.8% | 77.3% | 0.0% | 0.0% | 99.1% | 24,234 ms | 118,827 ms |
| 20261115T161450Z_groq_no-evidence-graph | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `rule-based` | 3 | 111 | 94.3% | 85.9% | 81.7% | 88.3% | 2.7% | 97.5% | 0.0% | 0.0% | 0.0% | 96.4% | 1,604 ms | 7,754 ms |
| 20261115T161430Z_extractive_no-evidence-graph | `extractive-fallback`, `rule-based` | 3 | 111 | 90.1% | 65.8% | 70.8% | 74.4% | 6.6% | 92.6% | 0.0% | 0.0% | 0.0% | 100.0% | 4 ms | 12 ms |
| 20261114T192953Z_groq | `extractive-fallback`, `groq/openai/gpt-oss-120b`, `nvidia/nemotron-3-ultra-550b-a55b`, `rule-based` | 3 | 95 | 96.8% | 75.1% | 83.0% | 81.6% | 2.0% | 100.0% | 68.2% | n/a | 0.0% | 98.9% | 1,258 ms | 21,179 ms |
| 20261114T192938Z_extractive | `extractive-fallback`, `rule-based` | 3 | 95 | 95.8% | 66.3% | 78.2% | 72.4% | 2.0% | 100.0% | 68.2% | n/a | 0.0% | 100.0% | 8 ms | 23 ms |

Runs are only comparable when they used the same questions, split and corpus. Check the code version and corpus hash in each run's `config.json`.
