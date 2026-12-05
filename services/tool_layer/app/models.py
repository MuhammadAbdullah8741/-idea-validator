from __future__ import annotations

from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, Field


class FetchRequest(BaseModel):
    url: AnyHttpUrl
    method: Literal["GET"] = "GET"
    max_bytes: int = Field(default=1_000_000, ge=1_000, le=5_000_000)


class FetchResponse(BaseModel):
    url: str
    status_code: int
    content_type: str
    text: str
    cached: bool
    sanitized_lines: int


class SourceSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    limit: int = Field(default=25, ge=1, le=100)
    page: int = Field(default=1, ge=1, le=10)
    cursor: str | None = Field(default=None, max_length=200)


class SourceSearchResponse(BaseModel):
    source: Literal["github", "reddit"]
    items: list[dict]
    next_cursor: str | None = None
    cached: bool = False
