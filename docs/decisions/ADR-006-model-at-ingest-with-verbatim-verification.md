# ADR-006: A model at ingest time, under verbatim verification, cached and snapshotted

Status: accepted

## Context

Structure has to be extracted from messy prose: which statements are facts, what they are about,
and what the changelog changed. A model is good at that. It is also able to invent a value, drop a
condition or cite a passage that does not exist, and a confident wrong fact would poison every
answer built on it.

## Decision

The model proposes; deterministic code decides.

- **Verbatim gate.** A claim is stored only if its value text appears in the passage it cites, after
  whitespace, case and typography normalisation. A change event is stored only if its old and new
  values appear in the changelog entry, and its effective date comes from the entry, never from the
  model. Rejections are counted by reason and reported. Nothing the model invents reaches the store.
- **Passage ids are repaired only inside the same document.** A short id is completed with the
  document prefix, and the value must still pass the gate.
- **Nothing is dropped silently.** A changelog entry that yields no verified event is recorded as
  unparsed. A claim that fails the gate is counted. Numeric coverage (the share of numbers in
  passages that an accepted claim carries) is reported as a recall check.
- **Fail safe.** If a candidate group of similar properties cannot be confirmed by the model, it is
  split, because a missed link only hides a possible conflict whereas a wrong merge invents one.
  If a call fails, the document is reported and the rest continue.
- **Untrusted input.** Document text is delimited and marked as data in every prompt. Injected spans
  are quarantined before extraction, so a poisoned sentence is never shown to the model.
- **Cache.** Every call is cached by stage, prompt version, model and exact content, so a rerun
  makes no model calls and is reproducible.
- **Snapshot.** The verified result is exported as `data/derived/kb_snapshot.json`, with sorted keys,
  no timestamps and no database ids, so it can be reviewed, diffed and reloaded without any key.

The model is consulted for document type only when structure is ambiguous. Where structure is
decisive no call is made, which keeps results deterministic and saves free-tier budget.

## Consequences

- Extraction recall is bounded by what survives the gate. Coverage and rejections show the cost.
- Prompt changes invalidate the cache for the affected stage, which is the intended behaviour.
- The prompts contain no product facts. Their examples use an invented product.
- Running without a key is supported by loading the committed snapshot.
