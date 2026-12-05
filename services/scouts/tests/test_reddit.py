import json

import httpx
import pytest

from scouts.reddit import RedditScout, post_to_card


def test_reddit_post_becomes_idea_card() -> None:
    card = post_to_card(
        {
            "id": "abc",
            "title": "I wish there was a better study group app",
            "selftext": "Scheduling with classmates is painful.",
            "permalink": "/r/college/comments/abc/example/",
            "subreddit": "college",
            "created_utc": 1_700_000_000,
        }
    )
    assert card is not None
    assert card.id == "reddit_abc"
    assert card.problem == "Scheduling with classmates is painful."
    assert card.niche_tags == ["college"]


def test_removed_post_is_ignored() -> None:
    assert (
        post_to_card(
            {
                "id": "abc",
                "title": "Removed",
                "permalink": "/r/test/abc",
                "removed_by_category": "moderator",
            }
        )
        is None
    )


@pytest.mark.anyio
async def test_collect_page_returns_cursor() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["cursor"] == "t3_previous"
        return httpx.Response(
            200,
            json={"items": [], "next_cursor": "t3_next"},
            request=request,
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    scout = RedditScout("http://tool-layer", client)
    cards, cursor = await scout.collect_page(cursor="t3_previous")
    assert cards == []
    assert cursor == "t3_next"
    await client.aclose()
