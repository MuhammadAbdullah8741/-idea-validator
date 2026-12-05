"""Compare a new capture with the old judged pool without inventing new labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--labels", type=Path, default=Path("eval/retrieval_human_labels.json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-queue", type=Path)
    parser.add_argument("--cards", type=Path, default=Path("eval/data/cards-snapshot.jsonl"))
    args = parser.parse_args()

    capture = json.loads(args.capture.read_text(encoding="utf-8"))
    old = json.loads(args.labels.read_text(encoding="utf-8"))
    judged = {
        (query["query"], item["evidence_id"]): item["relevance"]["agreed"]
        for query in old["queries"] for item in query["results"]
    }
    records = []
    for query in capture["queries"]:
        results = query["results"]
        known = [judged.get((query["query"], item["evidence_id"])) for item in results]
        records.append({
            "query": query["query"],
            "niche_hit": any(query["expected_niche"] in item["niche_tags"] for item in results),
            "judged_yes": known.count("Yes"),
            "judged_no": known.count("No"),
            "judged_unsure": known.count("Unsure"),
            "unjudged": known.count(None),
            "unique_cards": len({item["card_id"] for item in results}),
        })
    report = {
        "capture": str(args.capture),
        "queries": len(records),
        "niche_hit_rate_at_5": round(sum(row["niche_hit"] for row in records) / len(records), 4),
        "judged_yes_in_new_top_five": sum(row["judged_yes"] for row in records),
        "judged_no_in_new_top_five": sum(row["judged_no"] for row in records),
        "unjudged_in_new_top_five": sum(row["unjudged"] for row in records),
        "all_top_five_cards_unique": all(row["unique_cards"] == 5 for row in records),
        "note": "Old labels cover only old result evidence IDs. Unjudged new results need fresh human review; this is not an updated human relevance score.",
        "per_query": records,
    }
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    if args.review_queue:
        cards = {
            card["id"]: card for card in (
                json.loads(line) for line in args.cards.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        }
        lines = [
            "# Unjudged retrieval results (BM25 v2)", "",
            "The earlier independent labels do not cover these evidence IDs. Both members",
            "should label Yes, No, or Unsure independently using the query intent and snippet.",
            "A niche tag alone is not a relevance judgment.", "",
        ]
        for query in capture["queries"]:
            pending = [item for item in query["results"] if
                       (query["query"], item["evidence_id"]) not in judged]
            if not pending:
                continue
            lines += [f"## {query['query']}", ""]
            for item in pending:
                name = cards.get(item["card_id"], {}).get("name", "[title unavailable]")
                snippet = " ".join(item["quote"].split())[:300]
                lines += [
                    f"- **{name}** (`{item['evidence_id']}`)",
                    f"  - Source: {item['source']}; {item['url']}",
                    f"  - Snippet: {snippet}",
                    "  - M Abdullah: ☐ Yes ☐ No ☐ Unsure; reason: ____",
                    "  - M Umar: ☐ Yes ☐ No ☐ Unsure; reason: ____",
                    "  - Consensus: ☐ Yes ☐ No ☐ Unsure; resolution: ____",
                ]
            lines.append("")
        args.review_queue.parent.mkdir(parents=True, exist_ok=True)
        args.review_queue.write_text("\n".join(lines), encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
