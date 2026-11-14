"""The committed gold datasets are well formed and respect the anti-hard-coding rules."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from evaluation.harness.gold import GoldItem, load_datasets

DATASETS = Path(__file__).resolve().parents[3] / "evaluation" / "datasets"
REPO = DATASETS.parents[1]


@pytest.fixture(scope="module")
def items() -> list[GoldItem]:
    return load_datasets(DATASETS)


def test_enough_questions_with_both_splits(items: list[GoldItem]) -> None:
    samples = [i for i in items if i.id.startswith("S")]
    own = [i for i in items if not i.id.startswith("S")]
    assert len(samples) == 9
    assert len(own) >= 60
    assert {i.split for i in items} == {"dev", "test"}
    assert all(sum(i.split == s for i in items) >= 25 for s in ("dev", "test"))


def test_roughly_a_third_are_not_plain_answerable(items: list[GoldItem]) -> None:
    hard_to_answer = [i for i in items if not i.answerable]
    share = len(hard_to_answer) / len(items)
    assert 0.25 <= share <= 0.5, share


def test_every_status_and_level_is_represented(items: list[GoldItem]) -> None:
    statuses = {s for i in items for s in i.statuses}
    assert statuses == {"answered", "abstained", "clarify", "refused"}
    assert {"easy", "medium", "hard", "trap", "ambiguous", "misleading"} <= {i.level for i in items}


def test_expected_to_fail_questions_exist_and_explain_themselves(items: list[GoldItem]) -> None:
    failing = [i for i in items if i.expected_to_fail]
    assert {"R04", "R05", "A03", "A04", "X04", "V02"} <= {i.id for i in failing}
    assert all(len(i.fail_reason) > 20 for i in failing)


def test_every_cited_document_exists_in_the_knowledge_base(items: list[GoldItem]) -> None:
    kb = {p.name for p in (REPO / "data" / "kb").iterdir()}
    referenced = {
        doc
        for i in items
        for doc in (
            i.acceptable_citation_docs
            + i.superseded_docs
            + i.internal_docs
            + [d for group in i.expected_conflicts for d in group]
        )
    }
    assert referenced <= kb, sorted(referenced - kb)


def test_answerable_items_state_what_a_correct_answer_contains(items: list[GoldItem]) -> None:
    bare = [i.id for i in items if i.answerable and not i.required_facts]
    assert bare == []


def test_conversation_items_have_earlier_turns(items: list[GoldItem]) -> None:
    assert all(i.conversation for i in items if i.level == "conversation")


def test_no_evaluation_question_text_appears_in_src_or_config(items: list[GoldItem]) -> None:
    offenders: list[str] = []
    for subdir in ("src", "config"):
        for path in (REPO / subdir).rglob("*"):
            if path.suffix not in {".py", ".yaml", ".md", ".txt", ".json"} or not path.is_file():
                continue
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8").lower()
            offenders.extend(
                f"{path.name}: {i.id}"
                for i in items
                if len(i.question) > 12 and i.question.lower() in text
            )
    assert not offenders, offenders


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    entry = {
        "id": "Z1",
        "split": "dev",
        "level": "easy",
        "question": "q",
        "expected_status": "answered",
    }
    (tmp_path / "a.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")
    (tmp_path / "b.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        load_datasets(tmp_path)


def test_item_validation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="expected_status"):
        GoldItem(id="Z", split="dev", level="easy", question="q")
    with pytest.raises(ValueError, match="fail_reason"):
        GoldItem(
            id="Z",
            split="dev",
            level="easy",
            question="q",
            expected_status="answered",
            expected_to_fail=True,
        )


def test_split_and_id_filters() -> None:
    dev = load_datasets(DATASETS, split="dev")
    assert dev
    assert all(i.split == "dev" for i in dev)
    assert [i.id for i in load_datasets(DATASETS, ids={"S01"})] == ["S01"]
