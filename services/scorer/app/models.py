from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Dimension(str, Enum):
    DEMAND_PAIN = "demand_pain"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    FEASIBILITY = "feasibility"
    RISK = "risk"
    LEARNING = "learning"


class Evidence(BaseModel):
    evidence_id: str
    quote: str
    source: str
    url: str


class ScoreRequest(BaseModel):
    dimension: Dimension
    idea: dict[str, Any]
    profile: dict[str, Any]
    evidence: list[Evidence]
    features: dict[str, float | int | str | bool] = Field(default_factory=dict)
    rubric_version: str


class ScoreResponse(BaseModel):
    dimension: Dimension
    score: float | None = Field(default=None, ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str]
    reason: str
    rubric_version: str
    model: str
    abstained: bool = False
    fallback_used: bool = False
