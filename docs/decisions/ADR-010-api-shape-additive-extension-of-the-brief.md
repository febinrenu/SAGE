# ADR-010: API shape is an additive extension of the brief's contract

Status: accepted

## Context

The brief defines `POST /ask` with the fields `answer`, `status`, `citations[{doc_id, passage}]`,
`conflicts[{doc_ids, resolution}]`, `reasoning_summary`, `model` and `latency_ms`. It allows the
shape to be adapted if the same information is kept and the choice is documented.

## Decision

- Every field of the brief is kept, with exactly the same name and type. Fields are only ever
  added, never renamed or removed.
- The same handler serves the literal path `POST /ask` and the versioned `POST /api/v1/ask`.
- Additive fields: `request_id`, `conversation_id`, `reason_code`, `clarification`, `confidence`,
  `timings_ms` and `warnings` at the top level; `passage_id`, `title`, `doc_type` and `date` on each
  citation; `fact_key`, `values`, `status` and `basis` on each conflict.
- `abstained`, `refused` and `clarify` are valid outcomes and return HTTP 200. For `clarify`,
  `answer` holds the clarifying question (also in `clarification.question`). For `abstained`,
  `answer` holds a short plain-language explanation so a client always has something to show.
- Citations are resolved by the server: `passage` is the verbatim passage text, never model output.
- Errors use one envelope, `{"error": {"code", "message", "request_id", "details"}}`:
  400 validation, 404 unknown conversation, 413 body too large, 415 wrong content type, 429
  throttled, 503 not ready (with reasons) and 500 with no internal details.
- A caller-supplied `X-Request-ID` is echoed when well-formed; otherwise one is generated.

## Consequences

- Any client written against the brief keeps working unchanged.
- Contract tests assert the brief fields and types directly, so a rename would fail the build.
