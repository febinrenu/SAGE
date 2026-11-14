"""The JSON body of an /ask response, built from the domain result.

Pure and framework-free, so the API, the evaluation harness and the conversation record all
describe a turn the same way.
"""

from __future__ import annotations

from typing import Any

from sage.domain.answers import AskResult
from sage.domain.evidence import Conflict


def _conflict_payload(conflict: Conflict) -> dict[str, Any]:
    return {
        "doc_ids": list(conflict.doc_ids),
        "resolution": conflict.resolution,
        "fact_key": conflict.canonical_key,
        "values": [{"value": v.value_text, "doc_ids": list(v.doc_ids)} for v in conflict.values],
        "status": "resolved" if conflict.resolved else "unresolved",
        "basis": conflict.basis,
    }


def ask_result_to_payload(result: AskResult) -> dict[str, Any]:
    """Map the domain result to the JSON body. Pure, so contract tests need no HTTP."""
    clarification = result.clarification
    confidence = result.confidence
    timings = result.timings_ms
    payload: dict[str, Any] = {
        "answer": result.answer,
        "status": result.status.value,
        "citations": [
            {
                "doc_id": c.doc_id,
                "passage": c.passage,
                "passage_id": c.passage_id,
                "title": c.title,
                "doc_type": c.doc_type,
                "date": c.date.isoformat() if c.date else None,
            }
            for c in result.citations
        ],
        "conflicts": [_conflict_payload(c) for c in result.conflicts],
        "reasoning_summary": result.reasoning_summary,
        "model": result.model,
        "latency_ms": result.latency_ms,
        "request_id": result.request_id,
        "conversation_id": result.conversation_id,
        "reason_code": result.reason_code.value,
        "clarification": (
            None
            if clarification is None
            else {
                "question": clarification.question,
                "dimension": clarification.dimension,
                "options": list(clarification.options),
            }
        ),
        "confidence": (
            None
            if confidence is None
            else {
                "score": confidence.score,
                "label": confidence.label.value,
                "calibrated": confidence.calibrated,
                "factors": dict(confidence.factors),
            }
        ),
        "timings_ms": {
            "guard": timings.guard,
            "analysis": timings.analysis,
            "retrieval": timings.retrieval,
            "decision": timings.decision,
            "generation": timings.generation,
            "validation": timings.validation,
        },
        "warnings": list(result.warnings),
        "answer_segments": (
            [
                {"text": s.text, "citation_indices": list(s.citation_indices)}
                for s in result.segments
            ]
            if result.segments
            else None
        ),
    }
    return payload
