"""Computed source reliability: a Beta posterior over claims the timeline can adjudicate."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ReliabilityScope(StrEnum):
    DOC_TYPE = "doc_type"
    DOCUMENT = "document"


@dataclass(frozen=True, slots=True)
class ReliabilityStat:
    """alpha = 1 + accurate-at-time claims, beta = 1 + stale or contradicted claims."""

    scope: ReliabilityScope
    scope_id: str
    alpha: float
    beta: float
    adjudicated_n: int
    staleness: float

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def prior_only(self) -> bool:
        """True when no claim could be adjudicated, so the score is just the prior."""
        return self.adjudicated_n == 0
