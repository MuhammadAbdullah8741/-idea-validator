from __future__ import annotations

import json
import logging
import os

import httpx
from pydantic import ValidationError

from .models import ScoreRequest, ScoreResponse
from .rules import rule_score

logger = logging.getLogger(__name__)
DEFAULT_HOSTED_URL = "http://tool-layer:8001/hosted/gemini/generate"


class ScoringModelAdapter:
    def __init__(
        self,
        model_url: str | None = None,
        client: httpx.AsyncClient | None = None,
        hosted_enabled: bool | None = None,
        hosted_token: str | None = None,
        hosted_model: str | None = None,
        hosted_url: str | None = None,
    ) -> None:
        self.model_url = model_url or os.getenv("FINE_TUNED_MODEL_URL")
        self.client = client or httpx.AsyncClient(timeout=20)
        self.hosted_enabled = (
            hosted_enabled
            if hosted_enabled is not None
            else os.getenv("HOSTED_FALLBACK_ENABLED", "false").lower() == "true"
        )
        self.hosted_token = (
            hosted_token if hosted_token is not None else os.getenv("HOSTED_FALLBACK_TOKEN", "")
        )
        self.hosted_model = hosted_model or os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
        self.hosted_url = hosted_url or os.getenv("HOSTED_FALLBACK_URL", DEFAULT_HOSTED_URL)

    @staticmethod
    def _valid_result(result: ScoreResponse, request: ScoreRequest, allowed_ids: set[str]) -> bool:
        return (
            result.dimension == request.dimension
            and result.rubric_version == request.rubric_version
            and result.score is not None
            and not result.abstained
            and bool(result.evidence_ids)
            and set(result.evidence_ids).issubset(allowed_ids)
        )

    async def _hosted_score(self, request: ScoreRequest) -> ScoreResponse | None:
        evidence = request.evidence[:4]
        allowed_ids = {item.evidence_id for item in evidence}
        prompt = request.model_dump(mode="json")
        prompt["evidence"] = [
            {**item.model_dump(), "quote": item.quote[:160]} for item in evidence
        ]
        payload = {
            "systemInstruction": {"parts": [{"text": (
                "Score one startup idea dimension. Return only a JSON object with "
                "dimension, score, confidence, evidence_ids, reason, rubric_version, "
                "and abstained. Cite only supplied evidence IDs."
            )}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps(prompt, ensure_ascii=False)}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 256},
        }
        try:
            response = await self.client.post(
                self.hosted_url,
                headers={"x-hosted-fallback-token": self.hosted_token},
                json=payload,
            )
            response.raise_for_status()
            parts = response.json()["candidates"][0]["content"]["parts"]
            raw = "".join(part.get("text", "") for part in parts)
            parsed = _extract_json_object(raw)
            parsed["model"] = f"hosted-{self.hosted_model}"
            parsed["fallback_used"] = True
            result = ScoreResponse.model_validate(parsed)
            if self._valid_result(result, request, allowed_ids):
                logger.info("Hosted scorer fallback accepted")
                return result
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, ValidationError):
            logger.warning("Hosted scorer fallback failed or returned invalid output")
        else:
            logger.warning("Hosted scorer fallback returned unsupported citations or rubric")
        return None

    async def score(self, request: ScoreRequest) -> ScoreResponse:
        if not request.evidence:
            return rule_score(request)
        if self.model_url:
            for _attempt in range(2):
                try:
                    response = await self.client.post(
                        f"{self.model_url.rstrip('/')}/score",
                        json=request.model_dump(mode="json"),
                    )
                    response.raise_for_status()
                    result = ScoreResponse.model_validate(response.json())
                    if self._valid_result(
                        result, request, {item.evidence_id for item in request.evidence}
                    ):
                        return result
                except (httpx.HTTPError, ValueError, ValidationError):
                    continue
            logger.info("Fine-tuned scorer failed validation twice; using fallback")
            if self.hosted_enabled and self.hosted_token:
                result = await self._hosted_score(request)
                if result is not None:
                    return result
        return rule_score(request)

    async def close(self) -> None:
        await self.client.aclose()


def _extract_json_object(raw: str) -> dict:
    decoder = json.JSONDecoder()
    for index, char in enumerate(raw):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(raw[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("Hosted model returned no JSON object")
