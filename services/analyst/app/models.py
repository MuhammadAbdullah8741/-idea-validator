from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AnalysisCard(BaseModel):
    id: str
    name: str
    summary: str = ""
    problem: str = ""
    customer: str = ""
    niche_tags: list[str] = Field(default_factory=list)
    source: str
    url: str
    published_at: datetime | None = None


class AnalyseRequest(BaseModel):
    cards: list[AnalysisCard]
    months: int = Field(default=6, ge=3, le=24)


class NicheResult(BaseModel):
    name: str
    card_count: int
    source_count: int
    monthly_counts: dict[str, int]
    trend_slope: float
    status: Literal["rising", "flat", "saturated"]
    gaps: list[str]


class AnalyseResponse(BaseModel):
    analysed_cards: int
    niches: list[NicheResult]
    generated_at: datetime
    analysis_version: str = "niche-rules-v1"
