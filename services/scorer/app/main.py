from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from .adapter import ScoringModelAdapter
from .models import ScoreRequest, ScoreResponse
from .registry import registry


adapter = ScoringModelAdapter()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await adapter.close()


app = FastAPI(
    title="Idea Validator Scoring Model",
    version="0.1.0",
    lifespan=lifespan,
    description="Versioned rubric scoring with fine-tuned-model and deterministic fallback adapters.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "scorer"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/score", response_model=ScoreResponse)
async def score(request: ScoreRequest) -> ScoreResponse:
    try:
        registry.load(request.rubric_version)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    expected_dimension = request.rubric_version.split("@", 1)[0]
    if request.dimension.value != expected_dimension:
        raise HTTPException(status_code=400, detail="Rubric and dimension do not match")
    return await adapter.score(request)
