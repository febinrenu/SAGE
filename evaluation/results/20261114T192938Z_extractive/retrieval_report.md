# Retrieval ablation

Retrieval only, no model: the same code and corpus as the answer runs

| Configuration | k | Recall@k | Source coverage | Stale + current both | MRR | p50 | p95 |
|---|---|---|---|---|---|---|---|
| hybrid | 12 | 93.1% | 84.5% | 91.7% | 0.627 | 2.9 ms | 42.9 ms |
| bm25-only | 12 | 86.2% | 75.9% | 91.7% | 0.644 | 0.1 ms | 0.3 ms |
| dense-only | 12 | 96.6% | 88.6% | 95.8% | 0.616 | 1.6 ms | 3.5 ms |
| hybrid+rerank | 12 | 94.8% | 94.8% | 100.0% | 0.705 | 102.3 ms | 167.4 ms |

Ordering is deterministic: yes, every repeated query returned the same passages.

## Misses (no required source in the top k)

- **hybrid**: A04, V01, V02, C20
- **bm25-only**: M02, M03, A04, X06, V02, C20, N03, S09
- **dense-only**: A04, C20
- **hybrid+rerank**: M03, A04, X06

## Questions missing a current or a superseded source

- **hybrid**: C05, C12
- **bm25-only**: C12, S09
- **dense-only**: C05
- **hybrid+rerank**: none

Recall is whether any required source document appears among the passages returned. Source coverage is the share of all acceptable sources returned. Gold labels are drafts subject to review, so a miss can be a labelling problem as well as a retrieval one.
