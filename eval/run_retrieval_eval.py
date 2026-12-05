from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate KB niche retrieval at 5")
    parser.add_argument("--kb-url", default="http://localhost:8002")
    parser.add_argument(
        "--queries", default=str(Path(__file__).with_name("retrieval_queries.json"))
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--minimum-hit-rate", type=float)
    args = parser.parse_args()
    queries = json.loads(Path(args.queries).read_text(encoding="utf-8"))
    hits = 0
    reciprocal_rank = 0.0
    with httpx.Client(timeout=20) as client:
        for case in queries:
            response = client.post(
                f"{args.kb_url.rstrip('/')}/search",
                json={"query": case["query"], "limit": 5},
            )
            response.raise_for_status()
            results = response.json()["results"]
            rank = next(
                (
                    index
                    for index, item in enumerate(results, start=1)
                    if case["expected_niche"] in item["niche_tags"]
                ),
                None,
            )
            if rank:
                hits += 1
                reciprocal_rank += 1 / rank
    total = len(queries)
    result = {
        "queries": total,
        "niche_hit_rate_at_5": round(hits / total, 4),
        "mean_reciprocal_rank": round(reciprocal_rank / total, 4),
    }
    minimum = args.minimum_hit_rate
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        minimum = float(baseline["niche_hit_rate_at_5"]) if minimum is None else minimum
        result["baseline_hit_rate_at_5"] = minimum
        result["gate_passed"] = result["niche_hit_rate_at_5"] >= minimum
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    if minimum is not None and result["niche_hit_rate_at_5"] < minimum:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
