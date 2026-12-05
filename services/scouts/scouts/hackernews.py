from __future__ import annotations

import argparse
import asyncio
import html
import json
import re
from datetime import datetime, timezone

import httpx

from .models import IdeaCard
from .common import ingest_cards


HN_API = "https://hacker-news.firebaseio.com/v0"


def clean_html(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value)
    return " ".join(html.unescape(text).split())


def story_to_card(story: dict) -> IdeaCard | None:
    title = str(story.get("title") or "").strip()
    story_id = story.get("id")
    if not title or story_id is None or story.get("deleted") or story.get("dead"):
        return None
    body = clean_html(str(story.get("text") or ""))
    external_url = story.get("url")
    discussion_url = f"https://news.ycombinator.com/item?id={story_id}"
    timestamp = story.get("time")
    published = (
        datetime.fromtimestamp(timestamp, tz=timezone.utc) if timestamp else None
    )
    return IdeaCard(
        id=f"hn_{story_id}",
        name=title[:160],
        summary=(body or title)[:500],
        source="hackernews",
        url=external_url or discussion_url,
        published_at=published,
        fetched_at=datetime.now(timezone.utc),
        text="\n".join(part for part in (title, body, discussion_url) if part),
    )


class HackerNewsScout:
    def __init__(self, tool_layer_url: str, client: httpx.AsyncClient | None = None):
        self.tool_layer_url = tool_layer_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=20)

    async def _fetch_json(self, url: str):
        for attempt in range(3):
            response = await self.client.post(
                f"{self.tool_layer_url}/fetch",
                json={"url": url, "method": "GET", "max_bytes": 1_000_000},
            )
            if response.status_code != 429 or attempt == 2:
                break
            await asyncio.sleep(61)
        response.raise_for_status()
        return json.loads(response.json()["text"])

    async def collect(self, limit: int = 25, feed: str = "newstories") -> list[IdeaCard]:
        if feed not in {"newstories", "showstories", "askstories"} or not 1 <= limit <= 500:
            raise ValueError("Choose a supported feed and a limit between 1 and 500")
        ids = (await self._fetch_json(f"{HN_API}/{feed}.json"))[:limit]
        cards = []
        for start in range(0, len(ids), 6):
            stories = await asyncio.gather(*(
                self._fetch_json(f"{HN_API}/item/{story_id}.json")
                for story_id in ids[start:start + 6]
            ))
            cards.extend(card for story in stories if story and (card := story_to_card(story)))
        return cards

    async def close(self) -> None:
        await self.client.aclose()


async def run(tool_layer_url: str, limit: int, ingest_url: str | None = None, feed: str = "newstories") -> None:
    scout = HackerNewsScout(tool_layer_url)
    try:
        cards = await scout.collect(limit, feed)
        if ingest_url and cards:
            result = await ingest_cards(scout.client, ingest_url, "hackernews", cards)
            print(json.dumps(result, separators=(",", ":")))
        else:
            for card in cards:
                print(card.model_dump_json())
    finally:
        await scout.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Hacker News idea cards")
    parser.add_argument("--tool-layer", default="http://tool-layer:8001")
    parser.add_argument("--ingest-url", default=None)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--feed", choices=["newstories", "showstories", "askstories"], default="newstories")
    args = parser.parse_args()
    asyncio.run(run(args.tool_layer, args.limit, args.ingest_url, args.feed))


if __name__ == "__main__":
    main()
