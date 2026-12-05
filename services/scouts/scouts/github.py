from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx

from .common import ingest_cards
from .models import IdeaCard


def repository_to_card(repository: dict) -> IdeaCard | None:
    repository_id = repository.get("id")
    name = repository.get("full_name") or repository.get("name")
    url = repository.get("html_url")
    if repository_id is None or not name or not url or repository.get("archived"):
        return None
    description = str(repository.get("description") or "").strip()
    topics = [str(topic).lower() for topic in repository.get("topics", [])]
    pushed_at = repository.get("pushed_at") or repository.get("created_at")
    published = (
        datetime.fromisoformat(pushed_at.replace("Z", "+00:00")) if pushed_at else None
    )
    language = repository.get("language")
    text = "\n".join(
        part
        for part in (
            str(name),
            description,
            "Topics: " + ", ".join(topics) if topics else "",
            f"Language: {language}" if language else "",
        )
        if part
    )
    return IdeaCard(
        id=f"github_{repository_id}",
        name=str(name)[:160],
        summary=(description or str(name))[:500],
        customer="developers",
        niche_tags=topics[:10]
        or ([str(language).lower()] if language else ["devtools"]),
        stage="launched",
        source="github",
        url=url,
        published_at=published,
        fetched_at=datetime.now(timezone.utc),
        text=text,
    )


class GitHubScout:
    def __init__(self, tool_layer_url: str, client: httpx.AsyncClient | None = None):
        self.tool_layer_url = tool_layer_url.rstrip("/")
        self.client = client or httpx.AsyncClient(timeout=30)

    async def collect(
        self, limit: int = 25, query: str | None = None, page: int = 1
    ) -> list[IdeaCard]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=180)).date().isoformat()
        search_query = query or f"created:>={cutoff} stars:>=5 archived:false"
        response = await self.client.post(
            f"{self.tool_layer_url}/connectors/github/search",
            json={"query": search_query, "limit": limit, "page": page},
        )
        response.raise_for_status()
        return [
            card
            for item in response.json()["items"]
            if (card := repository_to_card(item)) is not None
        ]

    async def close(self) -> None:
        await self.client.aclose()


async def run(
    tool_layer_url: str,
    ingest_url: str | None,
    limit: int,
    pages: int,
    query: str | None,
) -> None:
    scout = GitHubScout(tool_layer_url)
    try:
        cards_by_id: dict[str, IdeaCard] = {}
        for page in range(1, pages + 1):
            page_cards = await scout.collect(limit, query=query, page=page)
            for card in page_cards:
                cards_by_id[card.id] = card
            if len(page_cards) < limit:
                break
        cards = list(cards_by_id.values())
        result = await ingest_cards(scout.client, ingest_url, "github", cards)
        if result:
            print(json.dumps(result, separators=(",", ":")))
        else:
            for card in cards:
                print(card.model_dump_json())
    finally:
        await scout.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect GitHub repository idea cards")
    parser.add_argument("--tool-layer", default="http://tool-layer:8001")
    parser.add_argument("--ingest-url", default=None)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--pages", type=int, default=1, choices=range(1, 11))
    parser.add_argument("--query", default=None)
    args = parser.parse_args()
    asyncio.run(
        run(args.tool_layer, args.ingest_url, args.limit, args.pages, args.query)
    )


if __name__ == "__main__":
    main()
