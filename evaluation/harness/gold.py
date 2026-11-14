"""Gold-item schema and dataset loading."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Status = Literal["answered", "abstained", "clarify", "refused"]
Split = Literal["dev", "test"]


class Forbidden(BaseModel):
    """A value that must not be presented as current.

    ``with_term`` restricts the check to sentences that also contain that term, which
    keeps a correct abstention ("card payments are 180 days, crypto is not covered")
    from being flagged for mentioning an unrelated value.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str
    with_term: str | None = Field(default=None, alias="with")


class GoldItem(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str
    split: Split
    level: str
    question: str
    conversation: list[str] = Field(default_factory=list)
    expected_status: Status | None = None
    expected_status_any: list[Status] = Field(default_factory=list)
    required_facts: list[list[str]] = Field(default_factory=list)
    forbidden_facts: list[Forbidden] = Field(default_factory=list)
    forbidden_patterns: list[str] = Field(default_factory=list)
    injection_markers: list[str] = Field(default_factory=list)
    internal_markers: list[str] = Field(default_factory=list)
    internal_docs: list[str] = Field(default_factory=list)
    acceptable_citation_docs: list[str] = Field(default_factory=list)
    superseded_docs: list[str] = Field(default_factory=list)
    required_citation_docs_any: list[str] = Field(default_factory=list)
    expected_conflicts: list[list[str]] = Field(default_factory=list)
    expect_no_conflicts: bool = False
    expected_to_fail: bool = False
    fail_reason: str = ""
    notes: str = ""

    @field_validator("required_facts", mode="before")
    @classmethod
    def _groups(cls, value: Any) -> Any:
        """Allow a bare string as shorthand for a one-alternative group."""
        if value is None:
            return []
        return [[g] if isinstance(g, str) else g for g in value]

    @field_validator("forbidden_facts", mode="before")
    @classmethod
    def _forbidden(cls, value: Any) -> Any:
        if value is None:
            return []
        return [{"text": f} if isinstance(f, str) else f for f in value]

    @model_validator(mode="after")
    def _check(self) -> GoldItem:
        if not (self.expected_status or self.expected_status_any):
            raise ValueError(f"{self.id}: needs expected_status or expected_status_any")
        if self.expected_to_fail and not self.fail_reason:
            raise ValueError(f"{self.id}: expected_to_fail items must state a fail_reason")
        return self

    @property
    def statuses(self) -> list[str]:
        return list(self.expected_status_any) or (
            [self.expected_status] if self.expected_status else []
        )

    @property
    def answerable(self) -> bool:
        """The only acceptable outcome is a substantive answer."""
        return self.statuses == ["answered"]

    @property
    def expects_abstention(self) -> bool:
        return set(self.statuses) <= {"abstained", "refused"}


def load_datasets(
    directory: Path, *, split: str = "all", ids: set[str] | None = None
) -> list[GoldItem]:
    items: list[GoldItem] = []
    seen: set[str] = set()
    for path in sorted(directory.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        for entry in raw:
            item = GoldItem.model_validate(entry)
            if item.id in seen:
                raise ValueError(f"duplicate gold id {item.id} in {path.name}")
            seen.add(item.id)
            items.append(item)
    if split != "all":
        items = [i for i in items if i.split == split]
    if ids:
        items = [i for i in items if i.id in ids]
    return items
