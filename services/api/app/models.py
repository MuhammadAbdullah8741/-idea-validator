from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


class Goal(str, Enum):
    STARTUP = "startup"
    PORTFOLIO = "portfolio"
    COURSE_PROJECT = "course_project"


class Verdict(str, Enum):
    GO = "GO"
    PIVOT = "PIVOT"
    NO_GO = "NO-GO"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class Stability(str, Enum):
    STABLE = "STABLE"
    BORDERLINE = "BORDERLINE"


class Dimension(str, Enum):
    DEMAND_PAIN = "demand_pain"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    FEASIBILITY = "feasibility"
    RISK = "risk"
    LEARNING = "learning"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=8, max_length=128)]


class LoginRequest(RegisterRequest):
    pass


class AuthResponse(BaseModel):
    user_id: str
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class StudentProfile(BaseModel):
    user_id: str = "demo-user"
    skills: list[str] = Field(default_factory=list)
    hours_per_week: Annotated[float, Field(gt=0, le=168)] = 10
    weeks_available: Annotated[int, Field(gt=0, le=104)] = 12
    team_size: Annotated[int, Field(gt=0, le=20)] = 2
    compute: Literal["laptop", "free_gpu", "paid"] = "laptop"
    goal: Goal = Goal.COURSE_PROJECT
    interests: list[str] = Field(default_factory=list)

    @property
    def total_hours(self) -> float:
        return self.hours_per_week * self.weeks_available * self.team_size


class DimensionScore(BaseModel):
    dimension: Dimension
    score: Annotated[float, Field(ge=0, le=5)]
    confidence: Annotated[float, Field(ge=0, le=1)]
    evidence_ids: list[str] = Field(default_factory=list)
    features: dict[str, float | int | str | bool] = Field(default_factory=dict)
    reason: str = ""
    rubric_version: str = "v1"
    model: str = "manual-demo"


class GateInput(BaseModel):
    independent_sources: Annotated[int, Field(ge=0)]
    platforms: Annotated[int, Field(ge=0)]
    estimated_build_hours: Annotated[float, Field(ge=0)]
    legal_or_safety_blocker: str | None = None
    duplicate_product: str | None = None


class ValidateRequest(BaseModel):
    title: Annotated[str, Field(min_length=3, max_length=160)]
    description: Annotated[str, Field(min_length=10, max_length=5000)]
    profile: StudentProfile
    gates: GateInput
    scores: list[DimensionScore]

    @model_validator(mode="after")
    def require_all_dimensions_once(self) -> "ValidateRequest":
        dimensions = [score.dimension for score in self.scores]
        expected = set(Dimension)
        if set(dimensions) != expected or len(dimensions) != len(expected):
            raise ValueError(
                "exactly one score is required for each of the six dimensions"
            )
        return self


class GateResult(BaseModel):
    evidence: Literal["pass", "fail"]
    feasibility: Literal["pass", "fail"]
    risk: Literal["pass", "fail"]
    duplicate: Literal["pass", "fail"]
    reason: str | None = None


class SensitivityResult(BaseModel):
    runs: int
    flipped: int
    examples: list[str] = Field(default_factory=list)


class WhatWouldMakeGo(BaseModel):
    change: str
    new_score: float
    new_verdict: Verdict


class VerdictResult(BaseModel):
    idea_id: str
    version: int = 1
    run_id: str
    verdict: Verdict
    stability: Stability
    score: float
    confidence: float
    gates: GateResult
    weights: dict[Dimension, float]
    thresholds: dict[str, float]
    scores: list[DimensionScore]
    weakest_dimension: Dimension | None = None
    what_would_make_go: list[WhatWouldMakeGo] = Field(default_factory=list)
    sensitivity: SensitivityResult
    versions: dict[str, str] = Field(
        default_factory=lambda: {
            "engine": "m11@v1",
            "rubrics": "r1",
            "profile_weights": "w1",
        }
    )


class RunRecord(BaseModel):
    validation_input: ValidateRequest | None = None
    run_id: str
    status: Literal["running", "waiting_for_approval", "completed", "failed"]
    result: VerdictResult | None = None
    events: list[dict[str, object]] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WhatIfRequest(BaseModel):
    scores: list[DimensionScore]


class EffortScenario(BaseModel):
    estimated_hours: float = Field(gt=0)


class ChallengeRequest(BaseModel):
    claim: str | None = Field(default=None, min_length=3, max_length=2000)
    dimension: Dimension | None = None
    objection: Literal["single_card", "low_confidence"] | None = None
    version: int | None = Field(default=None, ge=1)
    evidence_ids: list[str] = Field(default_factory=list)


class ChallengeResult(BaseModel):
    verdict: VerdictResult | None = None
    idea_id: str
    claim: str
    accepted: bool
    reason: str
    evidence_ids: list[str]
    critic_version: str
