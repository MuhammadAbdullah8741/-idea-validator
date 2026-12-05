from __future__ import annotations

from contextlib import asynccontextmanager
import os
import secrets

import httpx
from fastapi import FastAPI, Header, HTTPException

from .connectors import SourceConnectors
from .fetcher import ControlledFetcher
from .models import (
    FetchRequest,
    FetchResponse,
    SourceSearchRequest,
    SourceSearchResponse,
)
from .security import DomainRateLimiter


fetcher = ControlledFetcher()
connectors = SourceConnectors(fetcher.client)
hosted_limiter = DomainRateLimiter(30)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await fetcher.close()


app = FastAPI(
    title="Idea Validator Tool Layer",
    version="0.1.0",
    lifespan=lifespan,
    description="The only service allowed to fetch public internet data.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "tool-layer"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/fetch", response_model=FetchResponse)
async def fetch(request: FetchRequest) -> FetchResponse:
    try:
        return await fetcher.fetch(request)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=502,
            detail=f"upstream returned {error.response.status_code}",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="upstream request failed"
        ) from error


async def connector_call(call):
    try:
        return await call
    except RuntimeError as error:
        message = str(error)
        status_code = 503 if "credentials" in message else 429
        raise HTTPException(status_code=status_code, detail=message) from error
    except httpx.HTTPStatusError as error:
        raise HTTPException(
            status_code=502,
            detail=f"upstream returned {error.response.status_code}",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="upstream request failed"
        ) from error


@app.post("/connectors/github/search", response_model=SourceSearchResponse)
async def github_search(request: SourceSearchRequest) -> SourceSearchResponse:
    return await connector_call(connectors.search_github(request))


@app.post("/connectors/reddit/search", response_model=SourceSearchResponse)
async def reddit_search(request: SourceSearchRequest) -> SourceSearchResponse:
    return await connector_call(connectors.search_reddit(request))


@app.post("/hosted/gemini/generate")
async def hosted_gemini_generate(
    payload: dict,
    x_hosted_fallback_token: str | None = Header(default=None),
) -> dict:
    token = os.getenv("HOSTED_FALLBACK_TOKEN", "")
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not token or not api_key:
        raise HTTPException(503, "Hosted scorer fallback is not configured")
    if not x_hosted_fallback_token or not secrets.compare_digest(token, x_hosted_fallback_token):
        raise HTTPException(401, "Invalid hosted fallback token")
    if not isinstance(payload.get("contents"), list) or not payload.get("contents"):
        raise HTTPException(422, "Gemini prompt content is required")
    model = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    if not hosted_limiter.allow(url):
        raise HTTPException(429, "Hosted scorer rate limit exceeded")
    try:
        response = await fetcher.client.post(
            url, headers={"x-goog-api-key": api_key}, json=payload, timeout=30,
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as error:
        raise HTTPException(502, "Hosted scorer request failed") from error
