from __future__ import annotations

import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException

from .clients import ValidationClients
from .models import ValidationRequest, ValidationResponse
from .workflow import validate_idea


clients = ValidationClients(
    kb_url=os.getenv("KB_URL", "http://kb:8002"),
    scorer_url=os.getenv("SCORER_URL", "http://scorer:8006"),
    verdict_url=os.getenv("VERDICT_URL", "http://verdict:8007"),
)


def trace_records(result: ValidationResponse) -> list[dict]:
    records = [
        {
            "run_id": result.run_id,
            "step_id": index,
            "agent": item.agent,
            "kind": "error" if item.status == "failed" else "decision",
            "input_summary": f"Score {', '.join(value.value for value in item.dimensions)}",
            "output_summary": f"{item.status}; model_calls={item.model_calls}",
            "error": "validation agent failed" if item.status == "failed" else None,
            "service": "validators",
        }
        for index, item in enumerate(result.trace, 1)
    ]
    for index, score in enumerate(result.scores, len(records) + 1):
        parent = next(
            (position for position, item in enumerate(result.trace, 1)
             if score.dimension in item.dimensions),
            None,
        )
        records.append({
            "run_id": result.run_id,
            "step_id": index,
            "parent_step": parent,
            "agent": f"{score.dimension.value}-scorer",
            "kind": "decision",
            "tool": "score_fallback" if score.fallback_used else "score",
            "input_summary": f"Score {score.dimension.value}",
            "output_summary": f"model={score.model}; score={score.score}; abstained={score.abstained}",
            "service": "validators",
        })
    return records


async def publish_trace(result: ValidationResponse) -> None:
    base_url = os.getenv("AGENTICOPS_URL")
    if not base_url:
        return
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            await client.post(
                f"{base_url.rstrip('/')}/traces/batch", json={"records": trace_records(result)}
            )
    except httpx.HTTPError:
        pass


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await clients.close()


app = FastAPI(
    title="Idea Validator Validation Agents",
    version="0.1.0",
    lifespan=lifespan,
    description="Four parallel evidence-backed scoring agents feeding M11.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "validators"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/validate", response_model=ValidationResponse)
async def validate(request: ValidationRequest) -> ValidationResponse:
    try:
        result = await validate_idea(request, clients)
        await publish_trace(result)
        return result
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="Validation dependency failed"
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
