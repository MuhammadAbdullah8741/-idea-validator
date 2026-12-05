import httpx
import pytest

from app.main import trace_records
from app.clients import ValidationClients
from app.models import Dimension, DimensionScore, Evidence, ValidationProfile, ValidationRequest
from app.workflow import validate_idea


def request() -> ValidationRequest:
    return ValidationRequest(
        idea_id="idea_1",
        run_id="run_1",
        title="Education Study Matcher",
        description="Matches university students into compatible study groups.",
        niche="education",
        estimated_hours=120,
        profile=ValidationProfile(
            skills=["python", "react"],
            hours_per_week=10,
            weeks_available=12,
            team_size=2,
            goal="course_project",
            interests=["education"],
        ),
    )


@pytest.mark.anyio
async def test_four_agents_score_six_dimensions_then_call_verdict() -> None:
    score_calls = 0
    verdict_calls = 0

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal score_calls, verdict_calls
        if http_request.url.path == "/search":
            results = [
                {
                    "evidence_id": f"card_{index}#c0",
                    "card_id": f"card_{index}",
                    "quote": "Students struggle and need a study group app",
                    "source": ["hackernews", "github", "reddit"][index % 3],
                    "url": f"https://example.test/{index}",
                    "published_at": None,
                    "niche_tags": ["education"],
                    "score": 0.8,
                    "keyword_score": 0.8,
                    "vector_score": 0.8,
                }
                for index in range(4)
            ]
            return httpx.Response(200, json={"results": results}, request=http_request)
        if http_request.url.path == "/score":
            score_calls += 1
            payload = __import__("json").loads(http_request.content)
            return httpx.Response(
                200,
                json={
                    "dimension": payload["dimension"],
                    "score": 4,
                    "confidence": 0.8,
                    "evidence_ids": ["card_0#c0", "card_1#c0"],
                    "reason": "Evidence-backed score",
                    "rubric_version": payload["rubric_version"],
                    "model": "scorer-lora@test",
                    "abstained": False,
                    "fallback_used": False,
                },
                request=http_request,
            )
        if http_request.url.path == "/verdict":
            verdict_calls += 1
            return httpx.Response(
                200,
                json={"verdict": "GO", "score": 80, "confidence": 0.8},
                request=http_request,
            )
        return httpx.Response(404, request=http_request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    clients = ValidationClients("http://kb", "http://scorer", "http://verdict", client)
    result = await validate_idea(request(), clients)
    assert result.status == "completed"
    assert len(result.scores) == 6
    assert {item.dimension for item in result.scores} == set(Dimension)
    assert len(result.trace) == 4
    assert score_calls == 6
    assert verdict_calls == 1
    assert result.verdict["verdict"] == "GO"
    records = trace_records(result)
    assert len(records) == 10
    assert len({item["step_id"] for item in records}) == 10
    assert all(item["tool"] == "score" for item in records[4:])
    assert records[4]["parent_step"] == 1
    await client.aclose()


@pytest.mark.anyio
async def test_no_evidence_abstains_and_does_not_call_verdict() -> None:
    verdict_called = False

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal verdict_called
        if http_request.url.path == "/search":
            return httpx.Response(200, json={"results": []}, request=http_request)
        if http_request.url.path == "/score":
            payload = __import__("json").loads(http_request.content)
            return httpx.Response(
                200,
                json={
                    "dimension": payload["dimension"],
                    "score": None,
                    "confidence": 0,
                    "evidence_ids": [],
                    "reason": "No evidence",
                    "rubric_version": payload["rubric_version"],
                    "model": "scorer-rule-fallback@v1",
                    "abstained": True,
                    "fallback_used": True,
                },
                request=http_request,
            )
        if http_request.url.path == "/verdict":
            verdict_called = True
        return httpx.Response(500, request=http_request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    clients = ValidationClients("http://kb", "http://scorer", "http://verdict", client)
    result = await validate_idea(request(), clients)
    assert result.status == "insufficient_evidence"
    assert all(item.abstained for item in result.scores)
    assert verdict_called is False
    assert result.verdict is None
    assert sum(item.get("tool") == "score_fallback" for item in trace_records(result)) == 6
    await client.aclose()


@pytest.mark.anyio
async def test_confirmed_duplicate_requires_retrieved_citation_and_reaches_gate() -> None:
    class StubClients:
        verdict_input = None

        async def retrieve(self, _request):
            return [Evidence(
                evidence_id="card_1#c0", card_id="card_1", source="hackernews",
                card_name="Study Match", quote="Existing Study Match product",
                url="https://example.test/1",
            )]

        async def score(self, dimension, _request, _evidence, _features):
            return DimensionScore(
                dimension=dimension, score=2, confidence=0.8,
                evidence_ids=["card_1#c0"], reason="Cited evidence",
                rubric_version=f"{dimension.value}@v1", model="test",
            )

        async def verdict(self, payload):
            self.verdict_input = payload
            return {"verdict": "NO-GO"}

    clients = StubClients()
    confirmed = request().model_copy(update={
        "duplicate_product": "Study Match", "duplicate_evidence_id": "card_1#c0",
    })
    result = await validate_idea(confirmed, clients)
    assert result.validation_input["gates"]["duplicate_product"] == "Study Match"
    assert result.validation_input["scores"][0]["features"]["direct_duplicate_count"] == 1
    assert clients.verdict_input is not None
    invalid = request().model_copy(update={
        "duplicate_product": "Study Match", "duplicate_evidence_id": "unknown#c0",
    })
    with pytest.raises(ValueError, match="not retrieved"):
        await validate_idea(invalid, clients)
    wrong_name = request().model_copy(update={
        "duplicate_product": "Different Product", "duplicate_evidence_id": "card_1#c0",
    })
    with pytest.raises(ValueError, match="not present"):
        await validate_idea(wrong_name, clients)


def test_duplicate_confirmation_needs_both_fields() -> None:
    with pytest.raises(ValueError, match="both product name and evidence ID"):
        ValidationRequest.model_validate(
            {**request().model_dump(), "duplicate_product": "Study Match"}
        )
