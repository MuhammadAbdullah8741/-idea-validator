"""Validate BM25 review coverage and calculate metrics from captured result ranks."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    capture = load(ROOT / "results/retrieval-top5-bm25-v2.json")
    old = load(ROOT / "retrieval_human_labels.json")
    new = load(ROOT / "retrieval-bm25-v2-labels.json")
    old_labels = {
        (query["query"], item["evidence_id"]): item["relevance"]["agreed"]
        for query in old["queries"] for item in query["results"]
    }
    new_labels = {}
    reviewers = {"m_abdullah": Counter(), "m_umar": Counter()}
    for query in new["queries"]:
        for item in query["results"]:
            key = (query["query"], item["evidence_id"])
            if key in new_labels:
                raise ValueError(f"Duplicate reviewed evidence: {key}")
            relevance = item["relevance"]
            for name in reviewers:
                label = relevance[name]
                if label not in {"Yes", "No", "Unsure"}:
                    raise ValueError(f"Invalid {name} label for {key}: {label}")
                reviewers[name][label] += 1
            if relevance["agreed"] not in {"Yes", "No", "Unsure"}:
                raise ValueError(f"Invalid consensus label for {key}")
            new_labels[key] = relevance["agreed"]

    captured = {
        (query["query"], item["evidence_id"]): item
        for query in capture["queries"] for item in query["results"]
    }
    reused = set(captured) & set(old_labels)
    expected_new = set(captured) - reused
    if set(new_labels) != expected_new:
        raise ValueError(
            f"Review coverage mismatch: missing={len(expected_new - set(new_labels))}, "
            f"extra={len(set(new_labels) - expected_new)}"
        )
    for key in expected_new:
        item = captured[key]
        reviewed = next(
            result for query in new["queries"] if query["query"] == key[0]
            for result in query["results"] if result["evidence_id"] == key[1]
        )
        if reviewed["url"] != item["url"] or reviewed["source"] != item["source"]:
            raise ValueError(f"Reviewed source mismatch for {key}")

    counts = Counter()
    hits = 0
    reciprocal_rank = 0.0
    niche_hits = 0
    per_query = []
    for query in capture["queries"]:
        labels = [
            old_labels.get((query["query"], item["evidence_id"]))
            or new_labels[(query["query"], item["evidence_id"])]
            for item in query["results"]
        ]
        if len(labels) != 5:
            raise ValueError(f"Expected five results for {query['query']}")
        counts.update(labels)
        first_yes = next((rank for rank, label in enumerate(labels, 1) if label == "Yes"), None)
        hits += first_yes is not None
        reciprocal_rank += 1 / first_yes if first_yes else 0
        niche_hits += any(
            query["expected_niche"] in item["niche_tags"] for item in query["results"]
        )
        per_query.append({"query": query["query"], "labels_by_rank": labels, "first_yes_rank": first_yes})

    total = len(capture["queries"])
    result = {
        "capture": "eval/results/retrieval-top5-bm25-v2.json",
        "new_review": "eval/retrieval-bm25-v2-labels.json",
        "queries": total,
        "results": sum(counts.values()),
        "reused_prior_labels": len(reused),
        "newly_reviewed": len(new_labels),
        "reviewer_counts_on_new": {name: dict(value) for name, value in reviewers.items()},
        "consensus_counts_on_new": dict(Counter(new_labels.values())),
        "combined_consensus_counts": dict(counts),
        "niche_hit_rate_at_5": round(niche_hits / total, 4),
        "human_hit_rate_at_5": round(hits / total, 4),
        "human_precision_at_5": round(counts["Yes"] / (total * 5), 4),
        "human_mrr": round(reciprocal_rank / total, 4),
        "per_query": per_query,
    }
    output = ROOT / "results/retrieval-bm25-v2-human-evaluation.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "per_query"}, indent=2))


if __name__ == "__main__":
    main()
