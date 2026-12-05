from __future__ import annotations

import argparse
import asyncio
import html
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode

import httpx

from .common import ingest_cards
from .models import IdeaCard


def plain_text(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def question_to_card(question: dict, site: str) -> IdeaCard | None:
    question_id = question.get("question_id")
    title = plain_text(str(question.get("title") or ""))
    url = question.get("link")
    if question_id is None or not title or not url or question.get("closed_date"):
        return None
    body = plain_text(str(question.get("body") or ""))
    tags = [str(tag).lower() for tag in question.get("tags") or []]
    author = plain_text(str((question.get("owner") or {}).get("display_name") or ""))
    timestamp = question.get("creation_date")
    published = datetime.fromtimestamp(timestamp, tz=timezone.utc) if timestamp else None
    attribution = f"Question by {author} on {site} Stack Exchange (CC BY-SA): {url}"
    return IdeaCard(
        id=f"stackexchange_{site}_{question_id}",
        name=title[:160],
        summary=(body or title)[:500],
        problem=body[:1000],
        customer="developers",
        niche_tags=tags[:10],
        source="stackexchange",
        url=url,
        published_at=published,
        fetched_at=datetime.now(timezone.utc),
        text="\n".join(part for part in (title, body, attribution) if part),
    )


class StackExchangeScout:
    def __init__(self, tool_layer_url: str, client: httpx.AsyncClient | None = None):
        self.tool_layer_url = tool_layer_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=30)

    async def collect_page(self, site: str, limit: int,
                           page: int) -> tuple[list[IdeaCard], bool, int]:
        if not 1 <= limit <= 100 or page < 1 or not site.isalnum():
            raise ValueError("Choose an alphanumeric site, limit 1-100, and page >= 1")
        url = "https://api.stackexchange.com/2.3/questions?" + urlencode({
            "site": site, "pagesize": limit, "page": page,
            "sort": "creation", "filter": "withbody", "fromdate": 1525219200,
        })
        response = await self.client.post(
            f"{self.tool_layer_url}/fetch", json={"url": url, "max_bytes": 5_000_000}
        )
        response.raise_for_status()
        payload = json.loads(response.json()["text"])
        cards = [
            card for item in payload["items"]
            if (card := question_to_card(item, site)) is not None
        ]
        return cards, bool(payload.get("has_more")), int(payload.get("backoff") or 0)

    async def close(self) -> None:
        await self.client.aclose()


async def run(tool_layer_url: str, ingest_url: str | None, site: str,
              limit: int, pages: int) -> None:
    scout = StackExchangeScout(tool_layer_url)
    try:
        cards_by_id: dict[str, IdeaCard] = {}
        for page in range(1, pages + 1):
            cards, has_more, backoff = await scout.collect_page(site, limit, page)
            cards_by_id.update({card.id: card for card in cards})
            if backoff:
                await asyncio.sleep(backoff)
            if not has_more:
                break
        cards = list(cards_by_id.values())
        result = await ingest_cards(scout.client, ingest_url, "stackexchange", cards)
        if result:
            print(json.dumps(result, separators=(",", ":")))
        else:
            for card in cards:
                print(card.model_dump_json())
    finally:
        await scout.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect public Stack Exchange question cards")
    parser.add_argument("--tool-layer", default="http://tool-layer:8001")
    parser.add_argument("--ingest-url", default=None)
    parser.add_argument("--site", default="softwareengineering")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--pages", type=int, default=5, choices=range(1, 21))
    args = parser.parse_args()
    asyncio.run(run(args.tool_layer, args.ingest_url, args.site, args.limit, args.pages))


if __name__ == "__main__":
    main()
