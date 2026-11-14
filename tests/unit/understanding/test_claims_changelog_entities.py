"""Claim verification, changelog events and rename aliases."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

import pytest
from pydantic import BaseModel

from sage.application.ports import LLMRequest
from sage.application.understanding.changelog import interpret_changelog
from sage.application.understanding.claims import (
    extract_claims,
    normalise_for_match,
    quantity_hints,
)
from sage.application.understanding.entities import AliasCycleError, build_alias_table
from sage.domain.changes import ChangeEvent, ChangeKind
from sage.domain.claims import ExtractionMethod, Polarity, ValueKind
from sage.domain.documents import ParsedDocument
from sage.domain.errors import ProviderUnavailable
from sage.infrastructure.parsing.registry import default_parser


class Scripted:
    """A StructuredGenerator that returns a fixed payload (or raises) and records requests."""

    model_id = "fake/model"

    def __init__(self, payload: dict[str, Any] | None) -> None:
        self.payload = payload
        self.requests: list[LLMRequest] = []

    def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
        self.requests.append(request)
        if self.payload is None:
            raise ProviderUnavailable("down")
        return model_cls.model_validate(self.payload)


def parse(doc_id: str, text: str) -> ParsedDocument:
    return default_parser().parse(doc_id, text.encode("utf-8"))


def texts(doc: ParsedDocument) -> dict[str, str]:
    return {p.passage_id: p.indexable_text for p in doc.passages}


DOC = parse(
    "limits.md",
    "# Widget limits\n\n_Section: Ref_ · _Last updated: 2026-02-10_\n\n"
    "- Pro teams may hold 1,000 widgets per minute.\n"
    "- Widgets are archived after 90 days.\n"
    "- Supported methods: cards, wallets and transfers.\n",
)
P_LIMIT = next(p.passage_id for p in DOC.passages if "1,000" in p.text)
P_ARCHIVE = next(p.passage_id for p in DOC.passages if "90 days" in p.text)
P_METHODS = next(p.passage_id for p in DOC.passages if "Supported" in p.text)


def claim(passage_id: str, value: str, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "passage_id": passage_id,
        "subject": "Widgets",
        "attribute": "limit",
        "qualifiers": {},
        "value_text": value,
    }
    return base | extra


def run(payload: dict[str, Any] | None, doc_date: date | None = date(2026, 2, 10)):  # type: ignore[no-untyped-def]
    return extract_claims(Scripted(payload), DOC, texts(DOC), doc_date)


def test_a_verbatim_value_becomes_a_typed_claim() -> None:
    outcome = run(
        {"claims": [claim(P_LIMIT, "1,000 widgets per minute", qualifiers={"Plan": "Pro"})]}
    )
    (c,) = outcome.claims
    assert c.value.kind is ValueKind.NUMBER
    assert str(c.value.number) == "1000"
    assert c.qualifiers == (("plan", "Pro"),)
    assert c.asserted_at == date(2026, 2, 10)
    assert c.extraction_method is ExtractionMethod.PATTERN_AND_LLM
    assert outcome.rejections == []


def test_an_invented_value_is_rejected_and_counted() -> None:
    outcome = run({"claims": [claim(P_LIMIT, "5,000 widgets per minute")]})
    assert outcome.claims == []
    assert [r.reason for r in outcome.rejections] == ["value_not_in_passage"]


@pytest.mark.parametrize(
    ("item", "reason"),
    [
        (claim("nope#p999", "90 days"), "unknown_passage"),
        (claim(P_ARCHIVE, "   "), "empty_value"),
        (claim(P_ARCHIVE, "90 days", subject=" "), "missing_subject_or_attribute"),
        (claim(P_ARCHIVE, "90 days", attribute=""), "missing_subject_or_attribute"),
    ],
)
def test_malformed_claims_are_rejected_with_a_reason(item: dict[str, Any], reason: str) -> None:
    assert [r.reason for r in run({"claims": [item]}).rejections] == [reason]


def test_matching_ignores_case_whitespace_and_typography() -> None:
    assert normalise_for_match("  90 DAYS. ") == "90 days"
    assert normalise_for_match("it’s “fine” – ok") == 'it\'s "fine" - ok'
    outcome = run({"claims": [claim(P_ARCHIVE, "90   Days")]})
    assert len(outcome.claims) == 1


def test_duplicate_claims_are_stored_once_and_negation_is_kept() -> None:
    twice = [claim(P_ARCHIVE, "90 days"), claim(P_ARCHIVE, "90 days")]
    assert len(run({"claims": twice}).claims) == 1
    negated = run({"claims": [claim(P_ARCHIVE, "90 days", polarity="negated")]})
    assert negated.claims[0].polarity is Polarity.NEGATED


def test_undated_document_claims_have_no_assertion_date() -> None:
    assert (
        run({"claims": [claim(P_ARCHIVE, "90 days")]}, doc_date=None).claims[0].asserted_at is None
    )


def test_forum_claims_are_dated_by_their_post() -> None:
    thread = parse("t.txt", "Limit?\n===\n\n[a · 2023-11-02]\nIt is 500 per minute.\n")
    post = next(p for p in thread.passages if p.posted_at)
    item = claim(post.passage_id, "500 per minute")
    outcome = extract_claims(Scripted({"claims": [item]}), thread, texts(thread), date(2023, 11, 3))
    assert outcome.claims[0].asserted_at == date(2023, 11, 2)


def test_enumerations_need_two_verbatim_members() -> None:
    good = {
        "passage_id": P_METHODS,
        "entity_kind": "Payment Method",
        "members": ["cards", "wallets", "transfers"],
    }
    thin = {"passage_id": P_METHODS, "entity_kind": "x", "members": ["cards"]}
    invented = {"passage_id": P_METHODS, "entity_kind": "y", "members": ["cards", "crypto"]}
    outcome = run({"claims": [], "enumerations": [good, thin, invented]})
    assert [(e.entity_kind, e.members) for e in outcome.enumerations] == [
        ("payment method", ("cards", "wallets", "transfers"))
    ]


def test_numeric_coverage_reports_recall() -> None:
    outcome = run({"claims": [claim(P_LIMIT, "1,000 widgets per minute")]})
    assert 0 < outcome.coverage < 1  # the 90 in another passage is not carried by any claim
    full = run(
        {"claims": [claim(P_LIMIT, "1,000 widgets per minute"), claim(P_ARCHIVE, "90 days")]}
    )
    assert full.coverage == 1.0


def test_model_failure_is_reported_not_raised() -> None:
    outcome = run(None)
    assert outcome.claims == []
    assert outcome.error is not None
    assert "ProviderUnavailable" in outcome.error


def test_prompt_lists_passages_with_ids_and_number_hints() -> None:
    generator = Scripted({"claims": []})
    extract_claims(generator, DOC, texts(DOC), None)
    prompt = generator.requests[0].messages[1].content
    assert f"[{P_LIMIT}]" in prompt
    assert "numbers present:" in prompt
    assert quantity_hints("takes 5 days and costs 1.5%") == ["5 days", "1.5%"]


LOG = parse(
    "log.md",
    "# Changes\n\n_Section: Log_ · _Last updated: 2026-04-15_\n\n"
    "## 2026-04-15\nFee: the fee rises from 1% to 1.5%.\n\n"
    "## 2026-01-15\nEndpoint: v1 is removed. Sunset was 15 January 2026.\n\n"
    "## 2025-03-01\nPlans: Basic becomes Starter.\n\n"
    "## 2024-06-01\nA vague update happened.\n",
)
ENTRY = {p.entry_date: p.passage_id for p in LOG.passages if p.entry_date}


def event(day: date, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"passage_id": ENTRY[day], "kind": "changed", "subject": "Fees"}
    return base | extra


def test_events_take_their_date_from_the_entry_and_values_stay_verbatim() -> None:
    payload = {
        "events": [
            event(
                date(2026, 4, 15),
                attribute="instant fee",
                old_value_text="1%",
                new_value_text="1.5%",
            ),
            event(date(2026, 1, 15), kind="removed", subject="v1", sunset_text="15 January 2026"),
            event(
                date(2025, 3, 1),
                kind="renamed",
                subject="Basic",
                new_value_text="Starter",
                entity_kind="plan",
            ),
        ]
    }
    outcome = interpret_changelog(Scripted(payload), LOG, texts(LOG))
    by_kind = {e.kind: e for e in outcome.events}
    assert by_kind[ChangeKind.CHANGED].effective_date == date(2026, 4, 15)
    assert str(by_kind[ChangeKind.CHANGED].new_value.number) == "1.5"  # type: ignore[union-attr]
    assert by_kind[ChangeKind.REMOVED].sunset_date == date(2026, 1, 15)
    assert by_kind[ChangeKind.RENAMED].new_value_text == "Starter"
    assert outcome.entity_kinds == {"basic": "plan"}


def test_invented_values_unknown_entries_and_incomplete_renames_are_rejected() -> None:
    payload = {
        "events": [
            event(date(2026, 4, 15), old_value_text="1%", new_value_text="9%"),
            {"passage_id": "nope#p1", "kind": "changed", "subject": "X"},
            event(date(2025, 3, 1), kind="renamed", subject="Basic"),
            event(date(2026, 1, 15), subject=" "),
        ]
    }
    outcome = interpret_changelog(Scripted(payload), LOG, texts(LOG))
    assert outcome.events == []
    assert sorted({r.reason for r in outcome.rejections}) == [
        "missing_subject",
        "rename_incomplete",
        "unknown_entry",
        "value_not_in_entry",
    ]


def test_entries_without_a_verified_event_are_recorded_as_unparsed() -> None:
    payload = {"events": [event(date(2026, 4, 15), old_value_text="1%", new_value_text="1.5%")]}
    outcome = interpret_changelog(Scripted(payload), LOG, texts(LOG))
    assert len(outcome.events) == 1
    assert {u.passage_id for u in outcome.unparsed} == {
        ENTRY[date(2026, 1, 15)],
        ENTRY[date(2025, 3, 1)],
        ENTRY[date(2024, 6, 1)],
    }


def test_a_model_outage_marks_every_entry_unparsed() -> None:
    outcome = interpret_changelog(Scripted(None), LOG, texts(LOG))
    assert outcome.error is not None
    assert len(outcome.unparsed) == 4


def rename(old: str, new: str, day: str = "2025-03-01") -> ChangeEvent:
    return ChangeEvent(
        event_id=f"{old}>{new}",
        passage_id="p",
        doc_id="d",
        effective_date=date.fromisoformat(day),
        kind=ChangeKind.RENAMED,
        subject=old,
        attribute=None,
        scope=(),
        old_value=None,
        new_value=None,
        new_value_text=new,
    )


def test_alias_table_follows_rename_chains_to_the_final_name() -> None:
    table = build_alias_table(
        [rename("Basic", "Starter"), rename("Starter", "Launch", "2026-01-01")]
    )
    assert table.resolve("basic") == "Launch"
    assert table.resolve("Starter") == "Launch"
    assert table.resolve("Pro") == "Pro"
    assert set(table.terms_for("Launch")) == {"basic", "launch", "starter"}
    assert [a.alias for a in table.aliases] == ["basic", "starter"]


def test_non_rename_events_and_identity_renames_create_no_aliases() -> None:
    plain_change = replace(rename("A", "B"), kind=ChangeKind.CHANGED)
    assert build_alias_table([plain_change, rename("Same", "same")]).aliases == ()


def test_rename_cycles_are_an_error() -> None:
    with pytest.raises(AliasCycleError):
        build_alias_table([rename("A", "B"), rename("B", "A", "2025-04-01")])


def test_a_short_passage_id_is_resolved_only_inside_the_same_document() -> None:
    short = P_ARCHIVE.split("#", 1)[1]
    outcome = run({"claims": [claim(short, "90 days")]})
    assert [c.passage_id for c in outcome.claims] == [P_ARCHIVE]
    assert outcome.rejections == []
    other_doc = run({"claims": [claim("other.md#" + short, "90 days")]})
    assert [r.reason for r in other_doc.rejections] == ["unknown_passage"]


def test_a_resolved_short_id_still_faces_the_verbatim_value_gate() -> None:
    short = P_ARCHIVE.split("#", 1)[1]
    outcome = run({"claims": [claim(short, "365 days")]})
    assert outcome.claims == []
    assert [r.reason for r in outcome.rejections] == ["value_not_in_passage"]


def test_changelog_entries_are_sent_to_the_model_in_small_batches() -> None:
    from sage.application.understanding.changelog import BATCH_SIZE

    many = "# Log\n\n" + "".join(f"## 2026-01-{day:02d}\nChange {day}.\n\n" for day in range(1, 13))
    doc = parse("many.md", many)
    generator = Scripted({"events": []})
    outcome = interpret_changelog(generator, doc, texts(doc))
    batches = -(-12 // BATCH_SIZE)
    # The first calls are the batches; every entry they left uncovered is then asked on its own.
    assert len(generator.requests) == batches + 12
    assert all(r.max_tokens >= 3000 for r in generator.requests)
    single_prompts = {r.messages[-1].content for r in generator.requests[batches:]}
    assert len(single_prompts) == 12
    assert len(outcome.unparsed) == 12


def test_an_entry_a_batch_skipped_is_asked_again_on_its_own() -> None:
    lines = ["# Log", "", "## 2026-01-02", "A: the limit rises from 5 to 9.", ""]
    lines += ["## 2026-01-01", "B: the cap rises from 1 to 2.", ""]
    doc = parse("many.md", "\n".join(lines))
    first, second = [p.passage_id for p in doc.passages if p.entry_date]

    class SkipsOne(Scripted):
        def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
            self.requests.append(request)
            asked_alone = f"[{second}]" in request.messages[-1].content and (
                f"[{first}]" not in request.messages[-1].content
            )
            ids = [second] if asked_alone else [first]
            return model_cls.model_validate(
                {
                    "events": [
                        {
                            "passage_id": pid,
                            "kind": "changed",
                            "subject": "S",
                            "old_value_text": "1" if pid == second else "5",
                            "new_value_text": "2" if pid == second else "9",
                        }
                        for pid in ids
                    ]
                }
            )

    outcome = interpret_changelog(SkipsOne({}), doc, texts(doc))
    assert {e.passage_id for e in outcome.events} == {first, second}
    assert outcome.unparsed == []


def test_one_failed_batch_does_not_lose_the_others() -> None:
    class FailsFirst(Scripted):
        def generate[M: BaseModel](self, request: LLMRequest, model_cls: type[M]) -> M:
            if not self.requests:
                self.requests.append(request)
                raise ProviderUnavailable("down")
            return super().generate(request, model_cls)

    many = "# Log\n\n" + "".join(f"## 2026-01-{day:02d}\nChange {day}.\n\n" for day in range(1, 8))
    doc = parse("many.md", many)
    first_ids = [p.passage_id for p in doc.passages if p.entry_date][:5]
    good = {
        "events": [{"passage_id": doc.passages[-1].passage_id, "kind": "launched", "subject": "X"}]
    }
    outcome = interpret_changelog(FailsFirst(good), doc, texts(doc))
    reasons = {u.passage_id: u.reason for u in outcome.unparsed}
    assert all(reasons[pid] == "model call failed" for pid in first_ids)
    assert len(outcome.events) == 1
    assert outcome.error is not None


def test_the_stated_old_value_names_the_alias_not_a_category_subject() -> None:
    event = replace(rename("Plans", "Starter"), old_value_text="Basic")
    table = build_alias_table([event])
    assert table.resolve("Basic") == "Starter"
    assert table.resolve("Plans") == "Plans"  # a category word is not an alias


def test_alias_names_are_stripped_of_markup() -> None:
    table = build_alias_table(
        [replace(rename("`X-Old-Header`", "New-Header"), old_value_text="`X-Old-Header`")]
    )
    assert table.resolve("x-old-header") == "New-Header"
    assert table.resolve("`X-OLD-HEADER`") == "New-Header"


def test_a_passage_id_copied_with_its_brackets_is_still_resolved() -> None:
    outcome = run({"claims": [claim(f"[{P_ARCHIVE}]", "90 days")]})
    assert [c.passage_id for c in outcome.claims] == [P_ARCHIVE]
    short = P_ARCHIVE.split("#", 1)[1]
    assert [c.passage_id for c in run({"claims": [claim(f"[{short}]", "90 days")]}).claims] == [
        P_ARCHIVE
    ]


def test_a_spelled_out_number_is_found_by_its_digit_and_vice_versa() -> None:
    assert normalise_for_match("1") in normalise_for_match("One coupon per subscription.")
    assert normalise_for_match("three") in normalise_for_match("Retried 3 times")
    assert normalise_for_match("2") not in normalise_for_match("One coupon per subscription.")
    assert normalise_for_match("someone") == "someone"  # only whole words are read as numbers


def test_a_unit_written_once_is_accepted_and_an_invented_unit_is_not() -> None:
    from sage.application.understanding.changelog import stated_in_entry

    entry = normalise_for_match("The card refund window is extended from 90 to 180 days.")
    assert stated_in_entry("90 days", entry)
    assert stated_in_entry("180 days", entry)
    assert not stated_in_entry("90 hours", entry)
    assert not stated_in_entry("45 days", entry)


def test_a_launch_keeps_its_event_when_the_model_paraphrases_the_value() -> None:
    lines = ["# Log", "", "## 2024-10-14", "Payouts: instant payouts launch at 1%.", ""]
    doc = parse("log.md", "\n".join(lines))
    (pid,) = [p.passage_id for p in doc.passages if p.entry_date]
    payload = {
        "events": [
            {
                "passage_id": pid,
                "kind": "launched",
                "subject": "Payouts",
                "new_value_text": "instant payouts at one percent",
            }
        ]
    }
    outcome = interpret_changelog(Scripted(payload), doc, texts(doc))
    (launched,) = outcome.events
    assert launched.new_value_text is None
    assert next(r.reason for r in outcome.rejections) == "value_not_in_entry"
