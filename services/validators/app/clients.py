from __future__ import annotations

import httpx

from .models import Dimension, DimensionScore, Evidence, ValidationRequest


class ValidationClients:
    def __init__(
        self,
        kb_url: str,
        scorer_url: str,
        verdict_url: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.kb_url = kb_url.rstrip("/")
        self.scorer_url = scorer_url.rstrip("/")
        self.verdict_url = verdict_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=30)

    async def retrieve(
        self, request: ValidationRequest, limit: int = 20
    ) -> list[Evidence]:
        response = await self.client.post(
            f"{self.kb_url}/search",
            json={
                "query": f"{request.title} {request.description}"[:500],
                "filters": {
                    "niche": request.niche if request.niche != "general" else None
                },
                "limit": limit,
            },
        )
        response.raise_for_status()
        return [Evidence.model_validate(item) for item in response.json()["results"]]

    async def score(
        self,
        dimension: Dimension,
        request: ValidationRequest,
        evidence: list[Evidence],
        features: dict,
    ) -> DimensionScore:
        response = await self.client.post(
            f"{self.scorer_url}/score",
            json={
                "dimension": dimension.value,
                "idea": {
                    "title": request.title,
                    "description": request.description,
                    "niche": request.niche,
                    "estimated_hours": request.estimated_hours,
                },
                "profile": request.profile.model_dump(mode="json"),
                "evidence": [item.model_dump(mode="json") for item in evidence],
                "features": features,
                "rubric_version": f"{dimension.value}@v1",
            },
        )
        response.raise_for_status()
        return DimensionScore.model_validate(response.json())

    async def verdict(self, payload: dict) -> dict:
        response = await self.client.post(f"{self.verdict_url}/verdict", json=payload)
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        await self.client.aclose()
