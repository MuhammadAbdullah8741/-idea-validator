"""Prepare a blind, idea-grouped human scoring queue from unreviewed train rows."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

from jobs.finetune.dataset import DIMENSIONS, read_jsonl


ROOT = Path(__file__).resolve().parents[2]
IDEA_IDS = (
    "hn_50714430",  # go-to-market skills
    "hn_50714480",  # bug bounty website
    "hn_50714503",  # cloud infrastructure for agents
    "hn_50714552",  # search-trend analytics
    "hn_50714575",  # research map
    "hn_50714721",  # cognitive game
)
OUTPUT = ROOT / "outputs/scorer-review-v3/cases.json"
RUBRICS_OUTPUT = ROOT / "outputs/scorer-review-v3/rubrics.json"


def build_cases(records: list[dict]) -> list[dict]:
    by_key = {(row["idea_id"], row["dimension"]): row for row in records}
    cases = []
    for idea_id in IDEA_IDS:
        for dimension in DIMENSIONS:
            row = by_key[(idea_id, dimension)]
            if row.get("human_checked"):
                raise ValueError(f"Already reviewed: {row['example_id']}")
            cases.append({
                "case_id": row["example_id"],
                "idea_id": idea_id,
                "idea_name": row["idea"]["name"],
                "dimension": dimension,
                "rubric_version": row["rubric_version"],
                "evidence": [
                    {"evidence_id": item["evidence_id"],
                     "quote": item["quote"][:160],
                     "source": item["source"], "url": item["url"]}
                    for item in row["evidence"][:4]
                ],
            })
    if len(cases) != 36 or Counter(case["dimension"] for case in cases) != Counter(
        {dimension: 6 for dimension in DIMENSIONS}
    ):
        raise AssertionError("Expected six unreviewed ideas across all six dimensions")
    return cases


def main() -> None:
    records = read_jsonl(ROOT / "jobs/finetune/datasets/split/train.jsonl")
    held_out_ids = {row["idea_id"] for row in read_jsonl(
        ROOT / "jobs/finetune/datasets/split/test.jsonl"
    )}
    if held_out_ids.intersection(IDEA_IDS):
        raise ValueError("Review queue includes held-out test ideas")
    cases = build_cases(records)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rubrics = []
    for dimension in DIMENSIONS:
        source = ROOT / f"rubrics/{dimension}.v1.yaml"
        rubric = yaml.safe_load(source.read_text(encoding="utf-8"))
        for score, anchor in sorted(rubric["anchors"].items()):
            rubrics.append({
                "dimension": dimension, "score": int(score),
                "anchor": anchor, "source": str(source.relative_to(ROOT)),
            })
    RUBRICS_OUTPUT.write_text(
        json.dumps(rubrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(cases)} cases from {len(IDEA_IDS)} ideas to {OUTPUT}")


if __name__ == "__main__":
    main()
