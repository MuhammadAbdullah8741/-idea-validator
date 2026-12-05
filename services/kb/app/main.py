from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy import text

from .database import SessionLocal
from .models import (
    CardExport,
    CoverageResponse,
    IngestRequest,
    IngestResult,
    SearchRequest,
    SearchResponse,
)
from .store import store


app = FastAPI(
    title="Idea Validator Knowledge Base",
    version="0.1.0",
    description="Repeatable idea-card ingestion and hybrid evidence retrieval.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "knowledge-base"}


@app.get("/ready")
def ready() -> dict[str, str]:
    with SessionLocal() as session:
        session.execute(text("SELECT 1"))
    return {"status": "ready"}


@app.post("/ingest", response_model=IngestResult)
def ingest(request: IngestRequest) -> IngestResult:
    return store.ingest(request)


@app.post("/search", response_model=SearchResponse)
def search(request: SearchRequest) -> SearchResponse:
    return store.search(request)


@app.get("/coverage", response_model=CoverageResponse)
def coverage() -> CoverageResponse:
    return store.coverage()


@app.get("/cards", response_model=list[CardExport])
def cards(limit: int = 5000) -> list[CardExport]:
    return store.export_cards(min(max(limit, 1), 10_000))
