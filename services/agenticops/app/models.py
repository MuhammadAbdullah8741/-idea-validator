from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


class TraceRecord(BaseModel):
    run_id: str = Field(min_length=1, max_length=100)
    step_id: int = Field(ge=1)
    parent_step: int | None = Field(default=None, ge=1)
    agent: str = Field(min_length=1, max_length=100)
    kind: Literal["tool_call", "decision", "approval", "error"]
    tool: str | None = Field(default=None, max_length=100)
    input_summary: str = Field(default="", max_length=2000)
    output_summary: str = Field(default="", max_length=2000)
    cost_usd: float = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    retries: int = Field(default=0, ge=0)
    cache_hit: bool = False
    error: str | None = Field(default=None, max_length=500)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    service: str = Field(default="unknown", max_length=100)
    trace_version: str = "trace@v1"


class TraceBatch(BaseModel):
    records: list[TraceRecord] = Field(min_length=1, max_length=1000)


class IngestResult(BaseModel):
    received: int
    inserted: int
    duplicates: int


class RunSummary(BaseModel):
    run_id: str
    service: str
    started_at: datetime
    finished_at: datetime
    steps: int
    cost_usd: float
    latency_ms: int
    retries: int
    cache_hits: int
    errors: int
    status: Literal["completed", "failed"]


class PromptRegistration(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,99}$")
    version: str = Field(pattern=r"^v[0-9]+(?:\.[0-9]+)*$")
    template: str = Field(min_length=1, max_length=50_000)
    variables: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PromptRecord(PromptRegistration):
    content_hash: str
    active: bool
    created_at: datetime


class EvaluationCreate(BaseModel):
    evaluation_id: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    dataset_version: str = Field(min_length=1, max_length=100)
    metrics: dict[str, float | int | str | bool | None]
    passed: bool
    notes: str = Field(default="", max_length=5000)


class EvaluationRecord(EvaluationCreate):
    created_at: datetime


class Alert(BaseModel):
    code: str
    severity: Literal["warning", "critical"]
    message: str
    value: float
    threshold: float


class ArtifactCreate(BaseModel):
    artifact_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{2,149}$")
    run_id: str = Field(min_length=1, max_length=100)
    workflow: str = Field(min_length=1, max_length=100)
    workflow_version: str = Field(min_length=1, max_length=100)
    schema_version: str = "run-artifact@v1"
    input_payload: dict[str, Any]
    output_payload: dict[str, Any]
    config_versions: dict[str, str] = Field(default_factory=dict)
    source_commit: str | None = Field(default=None, max_length=100)


class ArtifactMetadata(BaseModel):
    artifact_id: str
    run_id: str
    workflow: str
    workflow_version: str
    schema_version: str
    content_hash: str
    source_commit: str | None
    created_at: datetime


class ArtifactRecord(ArtifactMetadata):
    input_payload: dict[str, Any]
    output_payload: dict[str, Any]
    config_versions: dict[str, str]
