from __future__ import annotations

import os

import httpx
from fastapi import FastAPI, HTTPException

from .analysis import analyse
from .models import AnalyseRequest, AnalyseResponse, AnalysisCard


app = FastAPI(
    title="Idea Validator Niche and Trend Analyst",
    version="0.1.0",
    description="Deterministic niche grouping, trends, saturation, and gap extraction.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "analyst"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/analyse", response_model=AnalyseResponse)
def analyse_cards(request: AnalyseRequest) -> AnalyseResponse:
    return analyse(request)


@app.post("/analyse-kb", response_model=AnalyseResponse)
async def analyse_knowledge_base(months: int = 6) -> AnalyseResponse:
    kb_url = os.getenv("KB_URL", "http://kb:8002").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(f"{kb_url}/cards", params={"limit": 10_000})
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="knowledge base unavailable"
        ) from error
    cards = [AnalysisCard.model_validate(item) for item in response.json()]
    return analyse(AnalyseRequest(cards=cards, months=months))
