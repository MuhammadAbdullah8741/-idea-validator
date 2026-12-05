from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class Dimension(str, Enum):
    DEMAND_PAIN = "demand_pain"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    FEASIBILITY = "feasibility"
    RISK = "risk"
    LEARNING = "learning"


class ValidationProfile(BaseModel):
    user_id: str = "discover-user"
    skills: list[str] = Field(default_factory=list)
    hours_per_week: float = Field(gt=0, le=168)
    weeks_available: int = Field(gt=0, le=104)
    team_size: int = Field(gt=0, le=20)
    compute: Literal["laptop", "free_gpu", "paid"] = "laptop"
    goal: Literal["startup", "portfolio", "course_project"]
    interests: list[str] = Field(default_factory=list)

    @property
    def available_hours(self) -> float:
        return self.hours_per_week * self.weeks_available * self.team_size


class ValidationRequest(BaseModel):
    idea_id: str
    run_id: str
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=5000)
    niche: str = "general"
    estimated_hours: float = Field(gt=0)
    profile: ValidationProfile
    duplicate_product: str | None = Field(default=None, min_length=2, max_length=160)
    duplicate_evidence_id: str | None = Field(default=None, min_length=3, max_length=160)

    @model_validator(mode="after")
    def duplicate_confirmation_is_complete(self) -> "ValidationRequest":
        if bool(self.duplicate_product) != bool(self.duplicate_evidence_id):
            raise ValueError("Confirm a duplicate with both product name and evidence ID")
        return self


class Evidence(BaseModel):
    evidence_id: str
    card_id: str
    card_name: str = ""
    quote: str
    source: str
    url: str


class DimensionScore(BaseModel):
    dimension: Dimension
    score: float | None = Field(default=None, ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str]
    reason: str
    rubric_version: str
    model: str
    abstained: bool = False
    fallback_used: bool = False


class AgentTrace(BaseModel):
    agent: str
    dimensions: list[Dimension]
    status: Literal["completed", "abstained", "failed"]
    model_calls: int


class ValidationResponse(BaseModel):
    validation_input: dict[str, Any] | None = None
    idea_id: str
    run_id: str
    status: Literal["completed", "insufficient_evidence", "failed"]
    evidence: list[Evidence]
    scores: list[DimensionScore]
    verdict: dict[str, Any] | None = None
    trace: list[AgentTrace]
