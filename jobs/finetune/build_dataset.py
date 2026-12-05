from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path
from typing import Any

from jobs.finetune.dataset import DIMENSIONS, example_id, write_jsonl


def request_json(url: str, payload: dict[str, Any] | None = None) -> Any:
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"},
        method="POST" if body else "GET",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def evidence_for(kb_url: str, card: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    query = " ".join(
        value for value in (card.get("name", ""), card.get("summary", ""), card.get("problem", "")) if value
    )[:500].strip()
    if len(query) < 2:
        query = str(card.get("id", "idea"))[:500]
    result = request_json(f"{kb_url.rstrip('/')}/search", {"query": query, "limit": limit})
    return [
        {
            "evidence_id": item["evidence_id"],
            "quote": item["quote"],
            "source": item["source"],
            "url": item["url"],
        }
        for item in result["results"]
    ]


def draft_records(
    cards: list[dict[str, Any]], kb_url: str, scorer_url: str, evidence_limit: int
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for card in cards:
        evidence = evidence_for(kb_url, card, evidence_limit)
        if not evidence:
            continue
        idea = {
            "id": card["id"], "name": card["name"], "summary": card["summary"],
            "problem": card.get("problem", ""), "customer": card.get("customer", ""),
            "niche_tags": card.get("niche_tags", []),
        }
        for dimension in DIMENSIONS:
            rubric_version = f"{dimension}@v1"
            score = request_json(
                f"{scorer_url.rstrip('/')}/score",
                {
                    "dimension": dimension, "idea": idea, "profile": {},
                    "evidence": evidence, "features": {}, "rubric_version": rubric_version,
                },
            )
            if score.get("abstained") or score.get("score") is None:
                continue
            records.append(
                {
                    "example_id": example_id(card["id"], dimension),
                    "idea_id": card["id"], "dimension": dimension,
                    "idea": idea, "profile": {}, "features": {}, "evidence": evidence,
                    "score": score["score"], "confidence": score["confidence"],
                    "evidence_ids": score["evidence_ids"], "reason": score["reason"],
                    "rubric_version": rubric_version, "draft_model": score.get("model"),
                    "human_checked": False, "reviewed_by": None, "reviewed_at": None,
                    "split": None,
                }
            )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Create unreviewed scorer examples from KB cards.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--kb-url", default="http://localhost:8002")
    parser.add_argument("--scorer-url", default="http://localhost:8006")
    parser.add_argument("--card-limit", type=int, default=5000)
    parser.add_argument("--evidence-limit", type=int, default=8)
    args = parser.parse_args()
    cards = request_json(f"{args.kb_url.rstrip('/')}/cards?limit={args.card_limit}")
    records = draft_records(cards, args.kb_url, args.scorer_url, args.evidence_limit)
    write_jsonl(args.output, records)
    print(f"wrote {len(records)} unreviewed draft examples to {args.output}")


if __name__ == "__main__":
    main()
