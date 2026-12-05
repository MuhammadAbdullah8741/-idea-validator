import json

import httpx
import pytest

from scouts.github import GitHubScout, repository_to_card


def test_repository_becomes_idea_card() -> None:
    card = repository_to_card(
        {
            "id": 123,
            "full_name": "student/study-planner",
            "description": "Plan assignments and deadlines",
            "html_url": "https://github.com/student/study-planner",
            "topics": ["education", "productivity"],
            "language": "Python",
            "pushed_at": "2026-11-01T12:00:00Z",
            "archived": False,
        }
    )
    assert card is not None
    assert card.id == "github_123"
    assert card.source == "github"
    assert "education" in card.niche_tags


def test_archived_repository_is_ignored() -> None:
    assert (
        repository_to_card(
            {
                "id": 1,
                "name": "old",
                "html_url": "https://github.com/x/old",
                "archived": True,
            }
        )
        is None
    )


@pytest.mark.anyio
async def test_collect_sends_query_and_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["query"] == "language:python"
        assert payload["page"] == 4
        return httpx.Response(200, json={"items": []}, request=request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    scout = GitHubScout("http://tool-layer", client)
    assert await scout.collect(query="language:python", page=4) == []
    await client.aclose()
