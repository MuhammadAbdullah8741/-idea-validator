from __future__ import annotations

from datetime import datetime, timezone

import httpx

from .models import IdeaCard


async def ingest_cards(
    client: httpx.AsyncClient,
    ingest_url: str | None,
    source: str,
    cards: list[IdeaCard],
) -> dict | None:
    if not ingest_url or not cards:
        return None
    batches = []
    for start in range(0, len(cards), 500):
        response = await client.post(
            f"{ingest_url.rstrip('/')}/ingest",
            json={
                "cards": [card.model_dump(mode="json") for card in cards[start:start+500]],
                "source_run_id": f"{source}-{datetime.now(timezone.utc).isoformat()}",
            },
        )
        response.raise_for_status()
        batches.append(response.json())
    if len(batches) == 1:
        return batches[0]
    return {"batches": batches, "received": sum(batch["received"] for batch in batches)}
