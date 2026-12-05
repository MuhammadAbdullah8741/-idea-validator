from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class WorkflowState(str, Enum):
    INTAKE = "intake"
    NICHE_SELECTION = "niche_selection"
    EVIDENCE_RETRIEVAL = "evidence_retrieval"
    IDEATION = "ideation"
    DEBATE = "debate"
    VALIDATION_QUEUE = "validation_queue"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class DiscoverProfile(BaseModel):
    skills: list[str] = Field(default_factory=list)
    hours_per_week: float = Field(gt=0, le=168)
    weeks_available: int = Field(gt=0, le=104)
    team_size: int = Field(gt=0, le=20)
    compute: Literal["laptop", "free_gpu", "paid"] = "laptop"
    goal: Literal["startup", "portfolio", "course_project"]
    interests: list[str] = Field(default_factory=list)

    @property
    def total_hours(self) -> float:
        return self.hours_per_week * self.weeks_available * self.team_size


class BudgetConfig(BaseModel):
    max_steps: int = Field(default=30, ge=5, le=200)
    max_cost_usd: float = Field(default=0.05, ge=0, le=10)
    max_retrieved_items: int = Field(default=20, ge=3, le=100)


class DiscoverRequest(BaseModel):
    profile: DiscoverProfile
    niche: str | None = Field(default=None, max_length=100)
    max_ideas: int = Field(default=5, ge=1, le=10)
    max_debate_rounds: int = Field(default=3, ge=1, le=3)
    deep_search: bool = False
    budget: BudgetConfig = Field(default_factory=BudgetConfig)


class Objection(BaseModel):
    claim: str
    category: Literal["evidence", "competition", "feasibility", "risk"]
    severity: Literal["low", "medium", "high"]
    basis: Literal["evidence", "profile"]
    evidence_ids: list[str] = Field(default_factory=list)
    accepted: bool = False
    critic_reason: str = ""


class IdeaCandidate(BaseModel):
    idea_id: str
    title: str
    description: str
    niche: str
    gap: str
    estimated_hours: float
    fit_score: float
    evidence_ids: list[str]
    objections: list[Objection] = Field(default_factory=list)
    status: Literal["survived", "dropped", "pending_validation", "validated"] = (
        "survived"
    )
    validation: dict[str, Any] | None = None


class TraceEvent(BaseModel):
    run_id: str
    step_id: int
    parent_step: int | None = None
    agent: str
    kind: Literal["tool_call", "decision", "approval", "error"]
    tool: str | None = None
    input_summary: str = ""
    output_summary: str = ""
    cost_usd: float = 0
    latency_ms: int = 0
    retries: int = 0
    cache_hit: bool = False
    error: str | None = None
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BudgetUsage(BaseModel):
    steps: int = 0
    cost_usd: float = 0
    retrieved_items: int = 0


class ApprovalRequest(BaseModel):
    approved: bool


class DiscoverRun(BaseModel):
    run_id: str
    status: Literal["running", "waiting_for_approval", "completed", "failed"]
    state: WorkflowState
    selected_niche: str | None = None
    ideas: list[IdeaCandidate] = Field(default_factory=list)
    dropped_ideas: list[IdeaCandidate] = Field(default_factory=list)
    approval_reason: str | None = None
    requested_additional_cost_usd: float = 0
    budget: BudgetConfig
    usage: BudgetUsage = Field(default_factory=BudgetUsage)
    trace: list[TraceEvent] = Field(default_factory=list)
