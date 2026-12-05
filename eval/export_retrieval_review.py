"""Export live KB results in a form that two people can review."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx


def compact(value: object, limit: int = 260) -> str:
    text = " ".join(str(value or "").split())
    return text[: limit - 1] + "…" if len(text) > limit else text


def main() -> None:
    parser = argparse.ArgumentParser(description="Export top-five KB results for human review")
    parser.add_argument("--kb-url", default="http://localhost:8002")
    parser.add_argument("--queries", type=Path, default=Path(__file__).with_name("retrieval_queries.json"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("retrieval-review-1555.md"))
    parser.add_argument("--json-output", type=Path, default=Path(__file__).with_name("results") / "retrieval-top5-1555.json")
    args = parser.parse_args()

    queries = json.loads(args.queries.read_text(encoding="utf-8"))
    kb_url = args.kb_url.rstrip("/")
    with httpx.Client(timeout=45) as client:
        coverage_response = client.get(f"{kb_url}/coverage")
        coverage_response.raise_for_status()
        coverage = coverage_response.json()
        cards_response = client.get(f"{kb_url}/cards", params={"limit": 10000})
        cards_response.raise_for_status()
        cards = {card["id"]: card for card in cards_response.json()}
        if len(cards) != coverage["cards"]:
            raise ValueError("Exported card count does not match live KB coverage")

        captured = []
        for item in queries:
            response = client.post(f"{kb_url}/search", json={"query": item["query"], "limit": 5})
            response.raise_for_status()
            results = response.json()["results"]
            captured.append({"query": item["query"], "expected_niche": item["expected_niche"], "results": results})

    now = datetime.now(timezone.utc).isoformat()
    artifact = {"captured_at_utc": now, "kb_url": kb_url, "coverage": coverage, "queries": captured}
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Retrieval results for member review",
        "",
        f"Captured: {now} from `{kb_url}`. KB: {coverage['cards']} cards, {coverage['chunks']} chunks; sources: "
        + ", ".join(f"{name} {count}" for name, count in coverage["sources"].items()) + ".",
        "",
        "Each member should mark whether the expected niche is right and whether each result actually answers the query. "
        "Record corrections and reasons separately before comparing answers. These are live search results, not human relevance labels.",
        "",
    ]
    for number, item in enumerate(captured, 1):
        lines += [
            f"## {number}. {item['query']}",
            "",
            f"Expected niche: `{item['expected_niche']}`",
            "",
        ]
        for rank, result in enumerate(item["results"], 1):
            card = cards.get(result["card_id"], {})
            title = compact(card.get("name") or "[missing title]", 180)
            snippet = compact(result.get("quote"), 300)
            lines += [
                f"**{rank}. {title}**",
                "",
                f"- Card ID: `{result['card_id']}`; evidence ID: `{result['evidence_id']}`",
                f"- Source: {result['source']}; [original post]({result['url']})",
                f"- Tags: {', '.join(result.get('niche_tags') or [])}",
                f"- Snippet: {snippet}",
                "- Relevant? ☐ Yes ☐ No ☐ Unsure",
                "",
            ]
        lines += ["Expected niche correct? ☐ Yes ☐ No; correction/reason: __________", ""]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {len(captured)} queries and {sum(len(q['results']) for q in captured)} results to {args.output}")


if __name__ == "__main__":
    main()
