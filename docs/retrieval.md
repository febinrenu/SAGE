# Retrieval

Retrieval finds candidate passages. It does not decide what is true or whether to answer; that
happens later, over the fact layer. Two properties matter more than ranking quality: customers
can never be shown internal or quarantined text, and stale pages must stay findable so the
system can explain a conflict.

## What is indexed

Only passages that are public and non-empty after quarantine. The retriever is built from a
`PassageSource`, and the only sources wired in yield public text, so internal material cannot
reach a result even by construction error elsewhere.

Each passage is indexed together with its document title and heading path, for example
`Payout schedule > Standard. Pro: 2 business days.` A one-line bullet says nothing about its
topic on its own, so matching on the bare bullet missed questions that never repeat its words.
Citations still quote the passage text alone.

## Hybrid candidates

1. **BM25**, written in-process (`infrastructure/indexes/bm25.py`): lowercased tokens, plural
   folding, identifiers such as `v9/gadgets` kept whole and also split, and common English stop
   words removed. `us` and `it` are kept because they are also country codes; `not` and `no`
   are kept because they change meaning.
2. **Dense**, using `BAAI/bge-small-en-v1.5` through fastembed on CPU, with exact cosine search
   over a NumPy matrix. Embeddings are cached on disk by content, so only unseen text is
   embedded.
3. **Reciprocal rank fusion** with `k = 60`. Ties are broken by passage id, so ordering is the
   same on every run.

The query may be widened with expansion terms (for example old and new names of a renamed
feature); the entity catalog that supplies them belongs to the understanding layer.

## Optional rerank

A cross-encoder can reorder the top 30 hybrid candidates. It only reorders passages the hybrid
retriever already returned. It is off by default (see the measurements below).

## What was measured

All numbers are on the **dev** split (31 questions that name gold documents), top 12 passages,
on a CPU laptop. Gold labels are drafts awaiting author review, so treat small differences as
noise. The test split has not been used to choose anything.

| Configuration | Recall@12 | Source coverage | Both stale and current | MRR | p50 | p95 |
|---|---|---|---|---|---|---|
| BM25 only (bare passages) | 83.9% | 67.5% | 78.6% | 0.41 | 0.5 ms | 4.7 ms |
| BM25 only (+ stop words) | 90.3% | 76.9% | 92.9% | 0.61 | 0.2 ms | 0.9 ms |
| Hybrid (bare passages) | 83.9% | n/a | n/a | n/a | n/a | n/a |
| Hybrid (+ title and headings) | 93.5% | 75.5% | 92.9% | 0.58 | 2.6 ms | 8.9 ms |
| **Hybrid (+ title, headings, stop words) - current** | **96.8%** | 81.2% | 92.9% | 0.60 | 2.2 ms | 7.2 ms |
| Dense only | 100% | 86.8% | 92.9% | 0.59 | 1.6 ms | 3.1 ms |
| Hybrid + cross-encoder rerank | 93.5% | 91.4% | 92.9% | 0.70 | 505 ms | 818 ms |

(The rerank row was measured before stop words were added.)

What these say:

- **Context in the index mattered most.** Prefixing title and headings moved hybrid recall from
  83.9% to 93.5%.
- **Stop words fixed BM25's weak leg** without touching anything corpus specific.
- **Dense alone beat hybrid on this split.** BM25 still adds exact-term matching for
  identifiers and error codes, which 31 questions cannot exercise well, so hybrid stays the
  default. The fusion weights were not tuned on 31 questions: that would overfit.
- **Rerank improves ordering and source coverage but costs about 500 ms** per query on CPU,
  far over the 150 ms retrieval target. It stays off. Whether better ordering improves
  answers can only be measured with the answering pipeline.
- Retrieval is deterministic: repeating every query returned identical passages.

Reproduce with `python -m evaluation.harness retrieval --split dev` after ingestion and
`build_understanding`.

## Known misses

On the dev split the hybrid retriever misses one question: a follow-up whose meaning depends on
an earlier turn when scored against retrieval alone. Rename questions depend on alias expansion
from the entity catalog. Retrieval recall is also not the same as answer quality: a conflict is
only explained if both the stale and the current source are returned, which the "both" column
measures.

## After retrieval

Retrieval only proposes passages. Evidence expansion (every version of the evidence behind each
matched fact, so a stale page and the one that supersedes it are both seen), the choice of the fact
that answers, and the evidence pack are part of answering: see the README's "Answering" section and
ADR-016.
