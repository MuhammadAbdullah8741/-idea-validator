import json

import httpx
import pytest

from app.agents import critic_check
from app.models import (
    BudgetConfig,
    DiscoverProfile,
    DiscoverRequest,
    Objection,
    WorkflowState,
)
from app.services import ServiceGateway
from app.workflow import DiscoverWorkflow


def request(**changes) -> DiscoverRequest:
    values = {
        "profile": DiscoverProfile(
            skills=["python", "react"],
            hours_per_week=10,
            weeks_available=12,
            team_size=2,
            goal="course_project",
            interests=["education"],
        ),
        "niche": "education",
        "max_ideas": 3,
        "max_debate_rounds": 2,
        "budget": BudgetConfig(max_steps=30, max_cost_usd=0.05, max_retrieved_items=10),
    }
    values.update(changes)
    return DiscoverRequest(**values)


def transport() -> httpx.MockTransport:
    def handler(http_request: httpx.Request) -> httpx.Response:
        if http_request.url.path == "/analyse-kb":
            return httpx.Response(
                200,
                json={
                    "analysed_cards": 20,
                    "niches": [
                        {
                            "name": "education",
                            "card_count": 20,
                            "source_count": 3,
                            "monthly_counts": {},
                            "trend_slope": 1,
                            "status": "rising",
                            "gaps": [
                                "Students struggle to find compatible study groups"
                            ],
                        }
                    ],
                    "generated_at": "2026-12-01T00:00:00Z",
                },
                request=http_request,
            )
        if http_request.url.path == "/search":
            items = [
                {
                    "evidence_id": f"card_{index}#c0",
                    "card_id": f"card_{index}",
                    "quote": "Students need better study group matching",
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
            return httpx.Response(
                200,
                json={
                    "query": "education",
                    "results": items,
                    "total_candidates": 4,
                },
                request=http_request,
            )
        if http_request.url.path == "/validate":
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "verdict": {"verdict": "GO", "score": 80},
                },
                request=http_request,
            )
        if http_request.url.path == "/check":
            body = json.loads(http_request.content)
            valid = set(body["valid_evidence_ids"])
            results = []
            for claim in body["claims"]:
                cited = set(claim["evidence_ids"])
                accepted = claim.get("profile_supported", False) or (
                    bool(cited) and cited.issubset(valid)
                )
                results.append(
                    {
                        "claim": claim["claim"], "accepted": accepted,
                        "reason": "checked by M12", "evidence_ids": claim["evidence_ids"] if accepted else [],
                        "injection_detected": False,
                    }
                )
            return httpx.Response(
                200, json={"results": results, "critic_version": "critic@v1"},
                request=http_request,
            )
        return httpx.Response(404, request=http_request)

    return httpx.MockTransport(handler)


@pytest.mark.anyio
async def test_discover_runs_bounded_debate_and_queues_survivors() -> None:
    client = httpx.AsyncClient(transport=transport())
    gateway = ServiceGateway("http://analyst", "http://kb", client=client)
    result = await DiscoverWorkflow(gateway).run(request())
    assert result.status == "completed"
    assert result.state == WorkflowState.COMPLETED
    assert result.selected_niche == "education"
    assert len(result.ideas) == 2
    assert len(result.dropped_ideas) == 1
    assert all(idea.status == "pending_validation" for idea in result.ideas)
    debate_events = [event for event in result.trace if event.agent == "skeptic-critic"]
    assert len(debate_events) == 2
    assert result.usage.cost_usd <= result.budget.max_cost_usd
    await client.aclose()


@pytest.mark.anyio
async def test_deep_search_pauses_before_budget_overrun() -> None:
    client = httpx.AsyncClient(transport=transport())
    gateway = ServiceGateway("http://analyst", "http://kb", client=client)
    limited = request(
        deep_search=True,
        budget=BudgetConfig(max_steps=30, max_cost_usd=0.005, max_retrieved_items=10),
    )
    result = await DiscoverWorkflow(gateway).run(limited)
    assert result.status == "waiting_for_approval"
    assert result.state == WorkflowState.WAITING_FOR_APPROVAL
    assert result.requested_additional_cost_usd == 0.015
    await client.aclose()


@pytest.mark.anyio
async def test_survivors_are_validated_in_parallel_when_service_is_configured() -> None:
    client = httpx.AsyncClient(transport=transport())
    gateway = ServiceGateway(
        "http://analyst",
        "http://kb",
        validators_url="http://validators",
        client=client,
    )
    result = await DiscoverWorkflow(gateway).run(request())
    assert result.status == "completed"
    assert all(idea.status == "validated" for idea in result.ideas)
    assert all(idea.validation["verdict"]["verdict"] == "GO" for idea in result.ideas)
    assert any(event.agent == "validation-agents" for event in result.trace)
    await client.aclose()


@pytest.mark.anyio
async def test_debate_uses_configured_m12_critic_service() -> None:
    client = httpx.AsyncClient(transport=transport())
    gateway = ServiceGateway(
        "http://analyst", "http://kb", critic_url="http://critic", client=client
    )
    result = await DiscoverWorkflow(gateway).run(request())
    events = [event for event in result.trace if event.agent == "skeptic-critic"]
    assert events
    assert all(event.tool == "critic.check" for event in events)
    assert any(
        objection.critic_reason == "checked by M12"
        for idea in result.ideas + result.dropped_ideas
        for objection in idea.objections
    )
    await client.aclose()


def test_critic_removes_unsupported_objection() -> None:
    objection = Objection(
        claim="An unsupported competitor claim",
        category="competition",
        severity="high",
        basis="evidence",
        evidence_ids=["missing#c0"],
    )
    checked = critic_check(objection, {"real#c0"})
    assert checked.accepted is False
    assert "discarded" in checked.critic_reason


@pytest.mark.anyio
async def test_service_gateway_retries_timeout() -> None:
    attempts = 0

    def handler(http_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.ConnectTimeout("temporary", request=http_request)
        return httpx.Response(200, json={"niches": []}, request=http_request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gateway = ServiceGateway("http://analyst", "http://kb", client=client)
    _, retries, _ = await gateway.analyse()
    assert retries == 1
    assert attempts == 2
    await client.aclose()
