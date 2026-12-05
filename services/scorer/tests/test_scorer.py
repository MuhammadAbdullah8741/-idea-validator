import json

import httpx
import pytest

from app.adapter import ScoringModelAdapter
from app.models import Dimension, Evidence, ScoreRequest
from app.rules import rule_score


def request(dimension: Dimension, evidence: bool = True) -> ScoreRequest:
    return ScoreRequest(
        dimension=dimension,
        idea={"title": "Study Matcher", "estimated_hours": 100},
        profile={"available_hours": 240},
        evidence=(
            [
                Evidence(
                    evidence_id="card_1#c0",
                    quote="Students struggle to find study groups",
                    source="hackernews",
                    url="https://example.test/1",
                ),
                Evidence(
                    evidence_id="card_2#c0",
                    quote="A second independent complaint",
                    source="reddit",
                    url="https://example.test/2",
                ),
            ]
            if evidence
            else []
        ),
        features={
            "complaint_count": 5,
            "competitor_count": 2,
            "direct_duplicate_count": 0,
            "gap_count": 2,
            "unique_feature_count": 2,
            "estimated_hours": 100,
            "available_hours": 240,
            "skill_match": 0.8,
            "risk_signal_count": 0,
            "new_skill_count": 2,
            "portfolio_components": 3,
        },
        rubric_version=f"{dimension.value}@v1",
    )


@pytest.mark.parametrize("dimension", list(Dimension))
def test_all_dimensions_return_bounded_evidence_backed_scores(
    dimension: Dimension,
) -> None:
    result = rule_score(request(dimension))
    assert result.score is not None
    assert 0 <= result.score <= 5
    assert result.evidence_ids == ["card_1#c0", "card_2#c0"]


def test_missing_evidence_causes_abstention() -> None:
    result = rule_score(request(Dimension.DEMAND_PAIN, evidence=False))
    assert result.abstained is True
    assert result.score is None
    assert result.confidence == 0


@pytest.mark.anyio
async def test_invalid_model_output_retries_then_falls_back() -> None:
    attempts = 0

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(200, json={"not": "valid"}, request=http_request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = ScoringModelAdapter("http://model", client)
    result = await adapter.score(request(Dimension.RISK))
    assert attempts == 2
    assert result.fallback_used is True
    assert result.model == "scorer-rule-fallback@v1"
    await client.aclose()


@pytest.mark.anyio
async def test_invalid_local_output_uses_valid_hosted_fallback() -> None:
    calls = []

    def handler(http_request: httpx.Request) -> httpx.Response:
        calls.append(http_request)
        if http_request.url.host == "model":
            return httpx.Response(200, json={"not": "valid"})
        answer = {
            "dimension": "risk", "score": 3, "confidence": 0.6,
            "evidence_ids": ["card_1#c0"], "reason": "Cited risk evidence",
            "rubric_version": "risk@v1", "abstained": False,
        }
        return httpx.Response(200, json={"candidates": [{"content": {
            "parts": [{"text": f"```json\n{json.dumps(answer)}\n```"}]
        }}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = ScoringModelAdapter("http://model", client, hosted_enabled=True,
                                  hosted_token="test-token")
    result = await adapter.score(request(Dimension.RISK))
    assert len(calls) == 3
    assert calls[2].url.host == "tool-layer"
    assert calls[2].headers["x-hosted-fallback-token"] == "test-token"
    assert result.model == "hosted-gemini-3.5-flash-lite"
    assert result.fallback_used is True
    assert result.score == 3
    assert result.evidence_ids == ["card_1#c0"]
    await client.aclose()


@pytest.mark.anyio
@pytest.mark.parametrize("invalid_ids", [[], ["unknown#c0"]])
async def test_hosted_invalid_citations_use_rule_fallback(invalid_ids: list[str]) -> None:
    calls = 0

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if http_request.url.host == "model":
            return httpx.Response(200, json={"not": "valid"})
        answer = {
            "dimension": "risk", "score": 3, "confidence": 0.6,
            "evidence_ids": invalid_ids, "reason": "Unsupported",
            "rubric_version": "risk@v1", "abstained": False,
        }
        return httpx.Response(200, json={"candidates": [{"content": {
            "parts": [{"text": json.dumps(answer)}]
        }}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = ScoringModelAdapter("http://model", client, hosted_enabled=True,
                                  hosted_token="test-token")
    result = await adapter.score(request(Dimension.RISK))
    assert calls == 3
    assert result.model == "scorer-rule-fallback@v1"
    await client.aclose()


@pytest.mark.anyio
async def test_local_empty_citations_are_retried_then_rejected() -> None:
    calls = 0

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={
            "dimension": "risk", "score": 3, "confidence": 0.6,
            "evidence_ids": [], "reason": "No citation", "rubric_version": "risk@v1",
            "model": "local", "abstained": False,
        })

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = ScoringModelAdapter("http://model", client, hosted_enabled=False)
    result = await adapter.score(request(Dimension.RISK))
    assert calls == 2
    assert result.model == "scorer-rule-fallback@v1"
    await client.aclose()
