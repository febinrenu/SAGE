"""Typed loader for config/sage.yaml. Unknown keys are rejected so typos fail loudly."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LimitsConfig(_Section):
    question_max_chars: int = Field(gt=0)


class RetrievalConfig(_Section):
    candidate_k: int = Field(gt=0)
    rrf_k: int = Field(gt=0)
    pack_max_passages: int = Field(gt=0)


class ResolutionConfig(_Section):
    tau_margin: float = Field(ge=0.0, le=1.0)
    recency_half_life_days: int = Field(gt=0)


class UnderstandingConfig(_Section):
    duplicate_similarity_threshold: float = Field(gt=0.0, le=1.0)
    canonical_group_similarity_threshold: float = Field(gt=0.0, le=1.0)


class SageConfig(_Section):
    version: int
    limits: LimitsConfig
    retrieval: RetrievalConfig
    resolution: ResolutionConfig
    understanding: UnderstandingConfig


def load_config(path: Path) -> SageConfig:
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    return SageConfig.model_validate(raw)
