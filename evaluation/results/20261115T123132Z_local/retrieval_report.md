# Retrieval ablation

| Configuration | k | Recall@k | Source coverage | Stale + current both | MRR | p50 | p95 |
|---|---|---|---|---|---|---|---|
| hybrid | 12 | 94.3% | 87.1% | 91.7% | 0.691 | 2.5 ms | 3.9 ms |
| bm25-only | 12 | 88.6% | 79.6% | 91.7% | 0.696 | 0.2 ms | 0.6 ms |
| dense-only | 12 | 97.1% | 90.6% | 95.8% | 0.675 | 3.6 ms | 6.7 ms |
| hybrid+rerank | 12 | 95.7% | 95.7% | 100.0% | 0.756 | 572.9 ms | 1008.5 ms |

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
