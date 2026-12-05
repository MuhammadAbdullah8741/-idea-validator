from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .models import ScoreRequest, ScoreResponse
from .runtime import ModelRuntime


app = FastAPI(
    title="Idea Validator Fine-tuned Scorer",
    version="0.1.0",
    description="Optional inference boundary for a reviewed-data QLoRA adapter.",
)
runtime = ModelRuntime()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "fine-tuned-scorer"}


@app.get("/ready")
def ready() -> dict[str, str | bool | None]:
    return {
        "status": "ready" if runtime.loaded else "not_ready",
        "configured": runtime.configured,
        "loaded": runtime.loaded,
        "error": runtime.load_error,
    }


@app.post("/score", response_model=ScoreResponse)
def score(request: ScoreRequest) -> ScoreResponse:
    if not runtime.configured:
        raise HTTPException(status_code=503, detail="MODEL_PATH is not configured")
    try:
        return runtime.score(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
