from __future__ import annotations

import argparse
import asyncio
import html
import json
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from .common import ingest_cards
from .models import IdeaCard


def article_to_card(article: dict) -> IdeaCard | None:
    article_id = article.get("id")
    title = html.unescape(str(article.get("title") or "")).strip()
    url = article.get("url")
    if article_id is None or not title or not url:
        return None
    description = html.unescape(str(article.get("description") or "")).strip()
    tags = [str(tag).lower() for tag in article.get("tag_list") or []]
    author = str((article.get("user") or {}).get("name") or "").strip()
    published_at = article.get("published_at")
    published = (
        datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if published_at else None
    )
    text = "\n".join(
        part for part in (title, description, f"Tags: {', '.join(tags)}" if tags else "",
                          f"By {author} on DEV" if author else "", str(url)) if part
    )
    return IdeaCard(
        id=f"devto_{article_id}",
        name=title[:160],
        summary=(description or title)[:500],
        niche_tags=tags[:10],
        source="devto",
        url=url,
        published_at=published,
        fetched_at=datetime.now(timezone.utc),
        text=text,
    )


class DevToScout:
    def __init__(self, tool_layer_url: str, client: httpx.AsyncClient | None = None):
        self.tool_layer_url = tool_layer_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=30)

    async def collect_page(self, tag: str, limit: int, page: int) -> list[IdeaCard]:
        if not 1 <= limit <= 100 or page < 1 or not tag.isalnum():
            raise ValueError("Choose an alphanumeric tag, limit 1-100, and page >= 1")
        url = "https://dev.to/api/articles?" + urlencode(
            {"tag": tag, "per_page": limit, "page": page}
        )
        response = await self.client.post(
            f"{self.tool_layer_url}/fetch", json={"url": url, "max_bytes": 2_000_000}
        )
        response.raise_for_status()
        payload = json.loads(response.json()["text"])
        return [card for item in payload if (card := article_to_card(item)) is not None]

    async def close(self) -> None:
        await self.client.aclose()


async def run(tool_layer_url: str, ingest_url: str | None, tag: str,
              limit: int, pages: int) -> None:
    scout = DevToScout(tool_layer_url)
    try:
        cards_by_id: dict[str, IdeaCard] = {}
        for page in range(1, pages + 1):
            cards = await scout.collect_page(tag, limit, page)
            cards_by_id.update({card.id: card for card in cards})
            if len(cards) < limit:
                break
        cards = list(cards_by_id.values())
        result = await ingest_cards(scout.client, ingest_url, "devto", cards)
        if result:
            print(json.dumps(result, separators=(",", ":")))
        else:
            for card in cards:
                print(card.model_dump_json())
    finally:
        await scout.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect public DEV article cards")
    parser.add_argument("--tool-layer", default="http://tool-layer:8001")
    parser.add_argument("--ingest-url", default=None)
    parser.add_argument("--tag", default="showdev")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--pages", type=int, default=5, choices=range(1, 21))
    args = parser.parse_args()
    asyncio.run(run(args.tool_layer, args.ingest_url, args.tag, args.limit, args.pages))


if __name__ == "__main__":
    main()
