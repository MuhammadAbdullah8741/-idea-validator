from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

try:
    from api_core.models import ValidateRequest, VerdictResult
    from api_core.verdict_engine import evaluate
except ModuleNotFoundError:
    from services.api.app.models import ValidateRequest, VerdictResult
    from services.api.app.verdict_engine import evaluate


class VerdictServiceRequest(BaseModel):
    idea_id: str
    run_id: str
    version: int = Field(default=1, ge=1)
    validation: ValidateRequest


app = FastAPI(
    title="Idea Validator Verdict Engine",
    version="0.1.0",
    description="Deterministic gates, weighted scores, thresholds, confidence, and sensitivity.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "verdict-engine"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


def compute(request: VerdictServiceRequest) -> VerdictResult:
    result = evaluate(request.validation, run_id=request.run_id)
    return result.model_copy(
        update={"idea_id": request.idea_id, "version": request.version}
    )


@app.post("/verdict", response_model=VerdictResult)
def verdict(request: VerdictServiceRequest) -> VerdictResult:
    return compute(request)


@app.post("/whatif", response_model=VerdictResult)
def what_if(request: VerdictServiceRequest) -> VerdictResult:
    return compute(request)
