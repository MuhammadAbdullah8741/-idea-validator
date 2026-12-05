"""Check the supplied human review records against the captured evaluation inputs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from eval.cases import VERDICTS, validate_cases


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(package: Path, captured_path: Path, queries_path: Path) -> dict:
    cases = read(package / "verdict_cases.json")
    notes = read(package / "verdict_review_notes.json")
    evidence = read(package / "verdict_case_evidence.json")
    query_review = read(package / "retrieval_query_review.json")
    human_labels = read(package / "retrieval_human_labels.json")
    corrected = read(package / "retrieval_queries.corrected.json")
    captured = read(captured_path)
    original_queries = read(queries_path)

    validate_cases(cases)
    assert len(cases) == len(notes) == len(evidence) == 12
    case_ids = {case["case_id"] for case in cases}
    assert case_ids == {note["case_id"] for note in notes}
    assert case_ids == {entry["case_id"] for entry in evidence}
    notes_by_id = {note["case_id"]: note for note in notes}
    for case in cases:
        if case["human_checked"]:
            assert case["human_verdict"] == notes_by_id[case["case_id"]]["agreed_verdict"]
            assert case["label_notes"] == notes_by_id[case["case_id"]]["agreed_reason"]
            assert "M Abdullah" in case["labelled_by"] and "M Umar" in case["labelled_by"]
    evidence_by_id = {entry["case_id"]: entry for entry in evidence}
    for case in cases:
        entry = evidence_by_id[case["case_id"]]
        assert entry["evidence_status"] == "synthetic_evaluation_fixture"
        available = {item["evidence_id"] for item in entry["items"]}
        assert available
        for score in case["validation"]["scores"]:
            assert set(score["evidence_ids"]) <= available
    for note in notes:
        assert note["agreed_verdict"] in VERDICTS
        assert note["agreed_reason"].strip()
        reviews = note["independent_reviews"]
        assert {item["reviewer"] for item in reviews} == {"M Abdullah", "M Umar"}
        assert all(item["verdict"] in VERDICTS and item["reason"].strip() for item in reviews)

    assert len(original_queries) == len(corrected) == len(captured["queries"]) == 20
    assert len(query_review["queries"]) == len(human_labels["queries"]) == 20
    assert human_labels["source_metadata"]["captured_at_utc"] == captured["captured_at_utc"]
    assert human_labels["source_metadata"]["coverage"] == captured["coverage"]
    counts = Counter()
    first_relevant_ranks = []
    for index, (original, accepted, source, reviewed, labelled) in enumerate(
        zip(original_queries, corrected, captured["queries"],
            query_review["queries"], human_labels["queries"]), start=1
    ):
        assert original["query"] == accepted["query"] == source["query"]
        assert original["query"] == reviewed["query"] == labelled["query"]
        assert reviewed["review_order"] == labelled["review_order"] == index
        assert reviewed["niche_review"]["agreed"]["expected_niche"] == accepted["expected_niche"]
        assert labelled["niche_review"]["agreed"]["expected_niche"] == accepted["expected_niche"]
        assert len(source["results"]) == len(labelled["results"]) == 5
        assert len(reviewed["top_five_review"]["results"]) == 5
        first = None
        for rank, (actual, decision, short) in enumerate(
            zip(source["results"], labelled["results"],
                reviewed["top_five_review"]["results"]), start=1
        ):
            assert decision["rank"] == short["rank"] == rank
            for key in ("card_id", "evidence_id", "quote", "source", "url"):
                assert decision[key] == actual[key]
            assert decision["card_id"] == short["card_id"]
            assert decision["evidence_id"] == short["evidence_id"]
            labels = decision["relevance"]
            assert {labels[k] for k in ("m_abdullah", "m_umar", "agreed")} <= {"Yes", "No", "Unsure"}
            assert all(labels[k] == short[k] for k in ("m_abdullah", "m_umar", "agreed"))
            assert labels["discussion"].strip()
            counts[labels["agreed"]] += 1
            if labels["agreed"] == "Yes" and first is None:
                first = rank
        if first is not None:
            first_relevant_ranks.append(first)

    assert sum(counts.values()) == 100
    return {
        "verdict_cases": len(cases),
        "verdict_labels": dict(Counter(note["agreed_verdict"] for note in notes)),
        "queries": len(corrected),
        "results": sum(counts.values()),
        "relevance_labels": dict(counts),
        "hit_rate_at_5": round(len(first_relevant_ranks) / len(corrected), 4),
        "mean_reciprocal_rank": round(sum(1 / rank for rank in first_relevant_ranks) / len(corrected), 4),
        "precision_at_5": round(counts["Yes"] / 100, 4),
        "synthetic_verdict_evidence": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate supplied independent human reviews")
    parser.add_argument("package", type=Path)
    parser.add_argument("--captured", type=Path, default=Path("eval/results/retrieval-top5-1555.json"))
    parser.add_argument("--queries", type=Path, default=Path("eval/retrieval_queries.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(validate(args.package, args.captured, args.queries), indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
