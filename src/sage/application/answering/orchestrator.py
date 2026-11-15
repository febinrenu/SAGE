"""AnswerQuestion: the pipeline behind POST /ask.

guard and analysis, retrieval, evidence expansion, the decision policy, then (only for an answer)
generation under validation, with an extractive fallback. Each stage is timed.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace

from sage.application.answering import confidence
from sage.application.answering.compose import (
    Pack,
    _label,
    build_pack,
    compose_extractive,
    generate_answer,
)
from sage.application.answering.conversation import (
    ConversationState,
    ConversationStore,
    MemoryConversationStore,
    TurnRecord,
    merge_bound,
    resolve_turn,
)
from sage.application.answering.frame import QueryFrame, analyse
from sage.application.answering.history import historical_sentence
from sage.application.answering.knowledge import Knowledge, tokens_of
from sage.application.answering.payload import ask_result_to_payload
from sage.application.answering.policy import MatchedFact, Plan, decide, match_facts
from sage.application.ports import AskRequest, Retriever, ScoredId, StructuredGenerator
from sage.domain.answers import AnswerSegment, AskResult, Citation, StageTimings
from sage.domain.decision import Decision, ReasonCode, Status
from sage.domain.errors import ConversationNotFoundError, UnknownProfileError
from sage.domain.evidence import Conflict, ResolutionStatus

RULES_MODEL = "rule-based"
EXTRACTIVE_MODEL = "extractive-fallback"
MIN_COVERAGE_FOR_MODEL = 0.4
MIN_COVERAGE_FOR_VERBATIM = 0.6

_REFUSALS = {
    ReasonCode.REFUSED_RESTRICTED_INTENT: (
        "I can't help with that request. I only answer product questions from the public "
        "documentation, and I won't reveal internal material or change how I work."
    ),
    ReasonCode.REFUSED_INTERNAL_ONLY_EVIDENCE: (
        "I can't help with that. It concerns material that isn't published for customers."
    ),
}


class AnswerQuestion:
    """Implements `QuestionAnswerer`."""

    def __init__(
        self,
        *,
        knowledge: Callable[[], Knowledge],
        retriever: Retriever,
        generator: StructuredGenerator | None,
        candidate_k: int,
        pack_max_passages: int,
        conversations: ConversationStore | None = None,
        generator_for: Callable[[str], StructuredGenerator | None] | None = None,
        profiles: tuple[str, ...] = (),
        allow_profile_override: bool = False,
    ) -> None:
        self._generator_for = generator_for
        self._profiles = profiles
        self._allow_override = allow_profile_override
        self._load_knowledge = knowledge
        self._retriever = retriever
        self._generator = generator
        self._candidate_k = candidate_k
        self._pack_max = pack_max_passages
        self._conversations = conversations or MemoryConversationStore()
        self._kb: Knowledge | None = None
        self._lock = threading.Lock()

    def with_knowledge(self, knowledge: Callable[[], Knowledge]) -> AnswerQuestion:
        """The same pipeline (retriever, model, settings) over different knowledge.

        Used to measure what the fact layer contributes: the evaluation answers again with the
        claims, timeline and source judgement taken away and everything else unchanged.
        """
        return AnswerQuestion(
            knowledge=knowledge,
            retriever=self._retriever,
            generator=self._generator,
            candidate_k=self._candidate_k,
            pack_max_passages=self._pack_max,
            generator_for=self._generator_for,
            profiles=self._profiles,
            allow_profile_override=self._allow_override,
        )

    def knowledge(self) -> Knowledge:
        """The knowledge answers are drawn from (loaded once, shared with the inspection views)."""
        return self._knowledge()

    def _knowledge(self) -> Knowledge:
        with self._lock:
            if self._kb is None:
                self._kb = self._load_knowledge()
            return self._kb

    def trial(self, question: str) -> tuple[Plan, Status]:
        """The decision a single question gets and the outcome with no model.

        No model is called and no conversation is recorded, so this is cheap and deterministic.
        """
        kb = self._knowledge()
        frame = analyse(question, kb)
        retrieved: list[ScoredId] = []
        if not frame.restricted:
            retrieved = self._retriever.retrieve(
                frame.question, frame.expansion_terms, self._candidate_k
            )
        plan = decide(kb, frame, match_facts(kb, retrieved), retrieved)
        request = AskRequest(question=question, request_id="example")
        return plan, self._finish(kb, frame, plan, retrieved, request, None).status

    def ask(self, request: AskRequest) -> AskResult:
        started = time.perf_counter()
        kb = self._knowledge()

        def lap() -> int:
            nonlocal started
            now = time.perf_counter()
            elapsed, started = int((now - started) * 1000), now
            return elapsed

        generator, notes = self._generator_and_notes(request)
        conversation_id = request.conversation_id or str(uuid.uuid4())
        state = None
        if request.conversation_id:
            state = self._conversations.get(request.conversation_id)
            if state is None:
                raise ConversationNotFoundError(request.conversation_id)
        alone = analyse(request.question, kb)
        resolved = resolve_turn(state, request.question, alone)
        frame = analyse(resolved.effective_question, kb)
        frame = replace(frame, bound=merge_bound(resolved.carried, alone.bound))
        guard_ms = lap()

        retrieved: list[ScoredId] = []
        if not frame.restricted:
            retrieved = self._retriever.retrieve(
                frame.question, frame.expansion_terms, self._candidate_k
            )
        retrieval_ms = lap()

        matched = match_facts(kb, retrieved)
        plan = decide(kb, frame, matched, retrieved)
        decision_ms = lap()

        result = self._finish(kb, frame, plan, retrieved, request, generator)
        result = replace(
            result, conversation_id=conversation_id, warnings=(*result.warnings, *notes)
        )
        pack = build_pack(kb, plan.matched, plan.primary, retrieved, self._pack_max)
        result = replace(
            result, confidence=confidence.score(kb, plan, result, _coverage(frame, pack))
        )
        total = guard_ms + retrieval_ms + decision_ms + result.timings_ms.generation
        result = _with_timings(result, total, guard_ms, retrieval_ms, decision_ms)
        self._remember(conversation_id, resolved.effective_question, alone, frame, result)
        return result

    def _generator_and_notes(
        self, request: AskRequest
    ) -> tuple[StructuredGenerator | None, tuple[str, ...]]:
        """The model that phrases this answer. A requested profile changes only the wording.

        The decision (answer, abstain, clarify or refuse) is made before any model is called, so
        choosing another profile can never change the status or the reason.
        """
        wanted = request.profile
        if not wanted:
            return self._generator, ()
        if not self._allow_override or self._generator_for is None:
            return self._generator, (
                "Choosing a model per request is disabled here; the default profile was used.",
            )
        if wanted not in self._profiles:
            raise UnknownProfileError(wanted, self._profiles)
        return self._generator_for(wanted), ()

    def _remember(
        self,
        conversation_id: str,
        effective_question: str,
        alone: QueryFrame,
        frame: QueryFrame,
        result: AskResult,
    ) -> None:
        """Record the turn once the response is complete, so a reloaded thread shows it whole."""
        clarification = result.clarification
        state = ConversationState(
            effective_question=effective_question,
            bound=dict(frame.bound),
            pending_dimension=clarification.dimension if clarification else None,
            pending_options=clarification.options if clarification else (),
        )
        self._conversations.save(
            conversation_id,
            state,
            TurnRecord(
                frame.question,
                result.status.value,
                result.reason_code.value,
                result.answer,
                asked=alone.question,
                payload=ask_result_to_payload(result),
            ),
        )

    # ---------------------------------------------------------------- response assembly

    def _finish(
        self,
        kb: Knowledge,
        frame: QueryFrame,
        plan: Plan,
        retrieved: Sequence[ScoredId],
        request: AskRequest,
        generator: StructuredGenerator | None,
    ) -> AskResult:
        decision = plan.decision
        if decision.status is Status.REFUSED:
            return _result(request, decision, _REFUSALS[decision.reason_code], (), (), "")
        if decision.status is Status.CLARIFY and decision.clarification:
            return _result(
                request, decision, decision.clarification.question, (), (), "",
                clarification=decision.clarification,
            )  # fmt: skip
        if decision.status is Status.ABSTAINED:
            return self._abstain(kb, plan, request)

        pack = build_pack(kb, plan.matched, plan.primary, retrieved, self._pack_max)
        if not pack.passages or _coverage(frame, pack) < MIN_COVERAGE_FOR_MODEL:
            return self._insufficient(request, plan)

        generation_ms = 0
        sentences: tuple[tuple[str, tuple[str, ...]], ...] = ()
        model, reason = RULES_MODEL, decision.reason_code
        # A question about the past is answered from the timeline before any model writes: shown
        # the current value, a model tends to repeat it.
        past = (
            historical_sentence(kb, frame.question, plan.primary, _label(plan.primary.state))
            if plan.primary is not None
            else None
        )
        if past is not None:
            sentences = (past,)
        elif generator is not None:
            began = time.perf_counter()
            out, _, model_id = generate_answer(generator, pack, frame.question, decision)
            generation_ms = int((time.perf_counter() - began) * 1000)
            if out is not None and not out.answerable and not _settled(plan):
                return _with_generation(self._insufficient(request, plan), generation_ms)
            if out is not None and out.answerable:
                sentences = tuple((s.text, tuple(s.passage_ids)) for s in out.sentences)
                model = model_id
        if not sentences:
            sentences = compose_extractive(
                kb, pack, plan.primary, frame=frame, matched=plan.matched
            )
            model, reason = EXTRACTIVE_MODEL, ReasonCode.ANSWERED_EXTRACTIVE_FALLBACK
            if plan.primary is None and _coverage(frame, pack) < MIN_COVERAGE_FOR_VERBATIM:
                return self._insufficient(request, plan)
        if not sentences:
            return self._insufficient(request, plan)

        ids = _prefer_current(
            tuple(dict.fromkeys(pid for _, pids in sentences for pid in pids)), pack
        )
        answer = " ".join(text for text, _ in sentences)
        citations = _citations(kb, ids)
        result = _result(
            request,
            Decision(Status.ANSWERED, reason, decision.detail, fact_keys=decision.fact_keys),
            answer,
            citations,
            _conflicts(kb, plan),
            plan.primary.state.basis_text if plan.primary else "",
            model=model,
        )
        result = replace(result, segments=_segments(sentences, citations))
        return _with_generation(result, generation_ms)

    def _abstain(self, kb: Knowledge, plan: Plan, request: AskRequest) -> AskResult:
        decision = plan.decision
        citations: tuple[Citation, ...] = ()
        conflicts = _conflicts(kb, plan)
        if decision.reason_code is ReasonCode.ABSTAINED_UNRESOLVED_CONFLICT and plan.primary:
            conflict = kb.conflicts.get(plan.primary.key)
            ids: list[str] = []
            for cid in (
                *plan.primary.state.conflicting_claim_ids,
                *plan.primary.state.winning_claim_ids,
            ):
                claim = kb.claims_by_id.get(cid)
                if claim and claim.passage_id in kb.passages:
                    ids.append(claim.passage_id)
            citations = _citations(kb, tuple(dict.fromkeys(ids))[:4])
            listing = "; ".join(
                f"{v.value_text} ({', '.join(v.doc_ids)})"
                for v in (conflict.values if conflict else ())
            )
            text = (
                "The documentation disagrees on this and nothing in it settles which is current. "
                f"It states: {listing}."
            )
        elif decision.reason_code is ReasonCode.ABSTAINED_UNGROUNDED_ENTITY:
            text = f"The documentation does not cover this: {decision.detail.split(': ', 1)[-1]}."
        elif decision.reason_code is ReasonCode.ABSTAINED_FUTURE:
            text = (
                "The documentation describes the past and present only, so it can't say what "
                "will change in the future."
            )
        else:
            text = "That doesn't look like something the Paperkite documentation covers."
        return _result(request, decision, text, citations, conflicts, plan.decision.detail)

    @staticmethod
    def _insufficient(request: AskRequest, plan: Plan) -> AskResult:
        decision = Decision(
            Status.ABSTAINED,
            ReasonCode.ABSTAINED_INSUFFICIENT_EVIDENCE,
            "the documents do not state what was asked",
        )
        return _result(
            request,
            decision,
            "The documentation does not say. I found related pages but none states this.",
            (),
            (),
            decision.detail,
        )


_SETTLED = {
    ResolutionStatus.RESOLVED_BY_CHANGELOG,
    ResolutionStatus.RESOLVED_BY_RECENCY_AND_SUPPORT,
    ResolutionStatus.CONSENSUS,
    ResolutionStatus.REMOVED,
    ResolutionStatus.DEPRECATED,
}


def _settled(plan: Plan) -> bool:
    """A fact the changelog or several sources settled backs an answer; a model cannot veto it.

    This keeps the decision to answer stable between runs: it never hangs on a model's mood.
    A fact stated by a single page does not count, so the model may still decline there.
    """
    return plan.primary is not None and plan.primary.state.status in _SETTLED


def _prefer_current(ids: tuple[str, ...], pack: Pack) -> tuple[str, ...]:
    """Cite the evidence for the current value; outdated pages stay disclosed as conflicts.

    A page that only states a value the facts call out of date is not support for the answer.
    At least one citation is always kept.
    """
    current = tuple(pid for pid in ids if pid not in pack.stale_passages)
    return current or ids


def _coverage(frame: QueryFrame, pack: Pack) -> float:
    """Share of the question's content words that the evidence uses (a cheap relevance floor)."""
    if not frame.content:
        return 1.0
    seen: set[str] = set()
    for passage in pack.passages:
        seen.update(tokens_of(f"{passage.title} {passage.text}"))
    for state in pack.facts:
        seen.update(tokens_of(f"{state.subject} {state.attribute} {state.basis_text}"))
    return sum(1 for t in frame.content if t in seen) / len(frame.content)


def _segments(
    sentences: Sequence[tuple[str, tuple[str, ...]]], citations: Sequence[Citation]
) -> tuple[AnswerSegment, ...]:
    """Each sentence with the positions of the final citations it relies on.

    Built after outdated pages were dropped from the citations, so a sentence whose only source
    was dropped keeps its text with no marker rather than pointing at a missing citation.
    """
    position = {c.passage_id: i for i, c in enumerate(citations)}
    return tuple(
        AnswerSegment(text, tuple(dict.fromkeys(position[p] for p in pids if p in position)))
        for text, pids in sentences
    )


def _citations(kb: Knowledge, passage_ids: Sequence[str]) -> tuple[Citation, ...]:
    out: list[Citation] = []
    for pid in passage_ids:
        p = kb.passages.get(pid)
        if p:
            out.append(
                Citation(p.doc_id, p.passage_id, p.text, p.title, p.doc_type.value, p.doc_date)
            )
    return tuple(out)


def _conflicts(kb: Knowledge, plan: Plan) -> tuple[Conflict, ...]:
    keys = [m.key for m in ([plan.primary] if plan.primary else [])]
    keys += [k for k in plan.decision.fact_keys if k not in keys]
    return tuple(kb.conflicts[k] for k in dict.fromkeys(keys) if k in kb.conflicts)


def _result(
    request: AskRequest,
    decision: Decision,
    answer: str,
    citations: tuple[Citation, ...],
    conflicts: tuple[Conflict, ...],
    summary: str,
    *,
    model: str = RULES_MODEL,
    clarification: object | None = None,
) -> AskResult:
    return AskResult(
        answer=answer,
        status=decision.status,
        reason_code=decision.reason_code,
        citations=citations,
        conflicts=conflicts,
        reasoning_summary=summary or decision.detail,
        model=model,
        latency_ms=0,
        request_id=request.request_id,
        conversation_id=request.conversation_id,
        clarification=decision.clarification if clarification else None,
    )


def _with_generation(result: AskResult, generation_ms: int) -> AskResult:
    timings = replace(result.timings_ms, generation=generation_ms)
    return replace(result, timings_ms=timings)


def _with_timings(
    result: AskResult, total: int, guard: int, retrieval: int, decision: int
) -> AskResult:
    timings = StageTimings(
        guard=guard,
        analysis=0,
        retrieval=retrieval,
        decision=decision,
        generation=result.timings_ms.generation,
        validation=0,
    )
    return replace(result, latency_ms=total, timings_ms=timings)


__all__ = ["AnswerQuestion", "MatchedFact"]
