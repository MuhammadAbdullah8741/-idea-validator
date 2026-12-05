from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone

import httpx

from .common import ingest_cards
from .models import IdeaCard


def post_to_card(post: dict) -> IdeaCard | None:
    post_id = post.get("id")
    title = str(post.get("title") or "").strip()
    permalink = post.get("permalink")
    if not post_id or not title or not permalink or post.get("removed_by_category"):
        return None
    body = str(post.get("selftext") or "").strip()
    if body in {"[deleted]", "[removed]"}:
        body = ""
    subreddit = str(post.get("subreddit") or "general").lower()
    timestamp = post.get("created_utc")
    published = (
        datetime.fromtimestamp(float(timestamp), tz=timezone.utc) if timestamp else None
    )
    return IdeaCard(
        id=f"reddit_{post_id}",
        name=title[:160],
        summary=(body or title)[:500],
        problem=body[:1000],
        niche_tags=[subreddit],
        source="reddit",
        url=f"https://www.reddit.com{permalink}",
        published_at=published,
        fetched_at=datetime.now(timezone.utc),
        text="\n".join(part for part in (title, body) if part),
    )


class RedditScout:
    def __init__(self, tool_layer_url: str, client: httpx.AsyncClient | None = None):
        self.tool_layer_url = tool_layer_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=30)

    async def collect(
        self,
        limit: int = 25,
        query: str = "need app OR wish there was OR alternative to",
    ) -> list[IdeaCard]:
        cards, _ = await self.collect_page(limit=limit, query=query)
        return cards

    async def collect_page(
        self,
        limit: int = 25,
        query: str = "need app OR wish there was OR alternative to",
        cursor: str | None = None,
    ) -> tuple[list[IdeaCard], str | None]:
        response = await self.client.post(
            f"{self.tool_layer_url}/connectors/reddit/search",
            json={"query": query, "limit": limit, "cursor": cursor},
        )
        response.raise_for_status()
        payload = response.json()
        cards = [
            card
            for item in payload["items"]
            if (card := post_to_card(item)) is not None
        ]
        return cards, payload.get("next_cursor")

    async def close(self) -> None:
        await self.client.aclose()


async def run(
    tool_layer_url: str,
    ingest_url: str | None,
    limit: int,
    pages: int,
    query: str,
) -> None:
    scout = RedditScout(tool_layer_url)
    try:
        cards_by_id: dict[str, IdeaCard] = {}
        cursor = None
        for _ in range(pages):
            page_cards, cursor = await scout.collect_page(limit, query, cursor)
            for card in page_cards:
                cards_by_id[card.id] = card
            if not cursor:
                break
        cards = list(cards_by_id.values())
        result = await ingest_cards(scout.client, ingest_url, "reddit", cards)
        if result:
            print(json.dumps(result, separators=(",", ":")))
        else:
            for card in cards:
                print(card.model_dump_json())
    finally:
        await scout.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Reddit idea cards")
    parser.add_argument("--tool-layer", default="http://tool-layer:8001")
    parser.add_argument("--ingest-url", default=None)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--pages", type=int, default=1, choices=range(1, 11))
    parser.add_argument(
        "--query", default="need app OR wish there was OR alternative to"
    )
    args = parser.parse_args()
    asyncio.run(
        run(args.tool_layer, args.ingest_url, args.limit, args.pages, args.query)
    )


if __name__ == "__main__":
    main()
