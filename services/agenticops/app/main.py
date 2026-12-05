from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import text

from .database import SessionLocal
from .models import (
    Alert, ArtifactCreate, ArtifactMetadata, ArtifactRecord, EvaluationCreate,
    EvaluationRecord, IngestResult, PromptRecord, PromptRegistration,
    RunSummary, TraceBatch, TraceRecord,
)
from .store import store
from .dashboard import DASHBOARD_HTML


@asynccontextmanager
async def lifespan(_app: FastAPI):
    store.create_schema()
    yield


def require_artifact_token(
    x_agenticops_token: str | None = Header(default=None),
) -> None:
    expected = os.getenv("AGENTICOPS_TOKEN")
    if not expected:
        raise HTTPException(
            status_code=503, detail="Secure artifact access is not configured"
        )
    if not x_agenticops_token or not secrets.compare_digest(
        x_agenticops_token, expected
    ):
        raise HTTPException(status_code=401, detail="Invalid AgenticOps token")


app = FastAPI(
    title="Idea Validator AgenticOps",
    version="0.1.0",
    description="Central traces, prompt versions, evaluations, metrics, and alerts.",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "agenticops"}


@app.get("/ready")
def ready() -> dict[str, str]:
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="trace database unavailable") from exc
    return {"status": "ready", "database": "ready"}


@app.post("/traces/batch", response_model=IngestResult, status_code=202)
def ingest_traces(batch: TraceBatch) -> IngestResult:
    return store.ingest(batch)


@app.get("/runs", response_model=list[RunSummary])
def list_runs(limit: int = Query(default=100, ge=1, le=1000)) -> list[RunSummary]:
    return store.runs(limit)


@app.get("/runs/{run_id}", response_model=RunSummary)
def get_run(run_id: str) -> RunSummary:
    try:
        return store.run_summary(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run not found") from exc


@app.get("/runs/{run_id}/events", response_model=list[TraceRecord])
def get_events(run_id: str) -> list[TraceRecord]:
    events = store.events(run_id)
    if not events:
        raise HTTPException(status_code=404, detail="Run not found")
    return events


@app.get("/metrics")
def metrics() -> Response:
    values = store.metrics()
    lines = [
        "# TYPE idea_validator_agenticops_runs_total counter",
        f"idea_validator_agenticops_runs_total {values['runs_total']}",
        "# TYPE idea_validator_agenticops_events_total counter",
        f"idea_validator_agenticops_events_total {values['events_total']}",
        "# TYPE idea_validator_agenticops_errors_total counter",
        f"idea_validator_agenticops_errors_total {values['errors_total']}",
        "# TYPE idea_validator_agenticops_cost_usd_total counter",
        f"idea_validator_agenticops_cost_usd_total {values['cost_usd_total']}",
        "# TYPE idea_validator_agenticops_latency_ms_total counter",
        f"idea_validator_agenticops_latency_ms_total {values['latency_ms_total']}",
        "# TYPE idea_validator_agenticops_retries_total counter",
        f"idea_validator_agenticops_retries_total {values['retries_total']}",
        "# TYPE idea_validator_agenticops_cache_hits_total counter",
        f"idea_validator_agenticops_cache_hits_total {values['cache_hits_total']}",
        "# TYPE idea_validator_agenticops_approvals_total counter",
        f"idea_validator_agenticops_approvals_total {values['approvals_total']}",
        "# TYPE idea_validator_agenticops_tool_calls_total counter",
        f"idea_validator_agenticops_tool_calls_total {values['tool_calls_total']}",
        "# TYPE idea_validator_agenticops_scorer_fallbacks_total counter",
        f"idea_validator_agenticops_scorer_fallbacks_total {values['scorer_fallbacks_total']}",
    ]
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/metrics.json")
def metrics_json() -> dict[str, float | int]:
    return store.metrics()


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard() -> str:
    return DASHBOARD_HTML


@app.get("/alerts", response_model=list[Alert])
def alerts() -> list[Alert]:
    values = store.metrics()
    events = max(1, int(values["events_total"]))
    error_rate = float(values["errors_total"]) / events
    average_latency = float(values["latency_ms_total"]) / events
    error_threshold = float(os.getenv("ALERT_ERROR_RATE", "0.05"))
    latency_threshold = float(os.getenv("ALERT_AVG_LATENCY_MS", "5000"))
    cost_threshold = float(os.getenv("ALERT_TOTAL_COST_USD", "10"))
    result: list[Alert] = []
    if error_rate > error_threshold:
        result.append(Alert(code="high_error_rate", severity="critical", message="Trace error rate exceeded its threshold.", value=error_rate, threshold=error_threshold))
    if average_latency > latency_threshold:
        result.append(Alert(code="high_latency", severity="warning", message="Average step latency exceeded its threshold.", value=average_latency, threshold=latency_threshold))
    if float(values["cost_usd_total"]) > cost_threshold:
        result.append(Alert(code="cost_budget", severity="critical", message="Observed trace cost exceeded its threshold.", value=float(values["cost_usd_total"]), threshold=cost_threshold))
    return result


@app.post("/prompts", response_model=PromptRecord, status_code=201)
def register_prompt(request: PromptRegistration) -> PromptRecord:
    try:
        return store.register_prompt(request)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/prompts/{name}/{version}/activate", response_model=PromptRecord)
def activate_prompt(name: str, version: str) -> PromptRecord:
    try:
        return store.activate_prompt(name, version)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Prompt version not found") from exc


@app.get("/prompts/{name}", response_model=PromptRecord)
def get_active_prompt(name: str, version: str | None = None) -> PromptRecord:
    try:
        return store.get_prompt(name, version)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Prompt not found") from exc


@app.post("/evaluations", response_model=EvaluationRecord, status_code=201)
def save_evaluation(request: EvaluationCreate) -> EvaluationRecord:
    try:
        return store.save_evaluation(request)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/evaluations", response_model=list[EvaluationRecord])
def list_evaluations(limit: int = Query(default=100, ge=1, le=1000)) -> list[EvaluationRecord]:
    return store.evaluations(limit)


@app.post(
    "/artifacts", response_model=ArtifactMetadata, status_code=201,
    dependencies=[Depends(require_artifact_token)],
)
def save_artifact(request: ArtifactCreate) -> ArtifactMetadata:
    try:
        return store.save_artifact(request)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get(
    "/artifacts/{artifact_id}", response_model=ArtifactRecord,
    dependencies=[Depends(require_artifact_token)],
)
def get_artifact(artifact_id: str) -> ArtifactRecord:
    try:
        return store.artifact(artifact_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Artifact not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
