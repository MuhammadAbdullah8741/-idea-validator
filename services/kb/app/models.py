from __future__ import annotations

from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, Field


class IdeaCard(BaseModel):
    id: str
    name: str
    summary: str
    problem: str = ""
    customer: str = ""
    niche_tags: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: float | None = None
    source: str
    url: AnyHttpUrl
    published_at: datetime | None = None
    fetched_at: datetime
    text: str


class IngestRequest(BaseModel):
    cards: list[IdeaCard] = Field(min_length=1, max_length=500)
    source_run_id: str | None = None


class IngestResult(BaseModel):
    run_id: str
    received: int
    added: int
    updated: int
    unchanged: int
    chunks_written: int


class SearchFilters(BaseModel):
    source: str | None = None
    niche: str | None = None
    published_after: datetime | None = None


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    filters: SearchFilters = Field(default_factory=SearchFilters)
    limit: int = Field(default=10, ge=1, le=50)


class EvidenceItem(BaseModel):
    evidence_id: str
    card_id: str
    card_name: str = ""
    quote: str
    source: str
    url: str
    published_at: datetime | None
    niche_tags: list[str]
    score: float
    keyword_score: float
    vector_score: float


class SearchResponse(BaseModel):
    query: str
    results: list[EvidenceItem]
    total_candidates: int
    retrieval_version: str = "bm25-card-v2"


class CoverageResponse(BaseModel):
    cards: int
    chunks: int
    sources: dict[str, int]
    niches: dict[str, int]
    oldest_published_at: datetime | None
    newest_published_at: datetime | None


class CardExport(BaseModel):
    id: str
    name: str
    summary: str
    problem: str
    customer: str
    niche_tags: list[str]
    stage: str
    funding_usd: float | None
    source: str
    url: str
    published_at: datetime | None
    fetched_at: datetime
    text: str
