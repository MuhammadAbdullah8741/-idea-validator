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
