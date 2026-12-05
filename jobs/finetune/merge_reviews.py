from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from jobs.finetune.dataset import read_jsonl, write_jsonl


REVIEW_FIELDS = (
    "score", "confidence", "evidence_ids", "reason",
    "human_checked", "reviewed_by", "reviewed_at",
)


def merge_reviews(
    master: list[dict[str, Any]], reviewed: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int]:
    by_id = {str(item["example_id"]): dict(item) for item in master}
    merged = 0
    for review in reviewed:
        if not review.get("human_checked"):
            continue
        example_id = str(review.get("example_id", ""))
        original = by_id.get(example_id)
        if not original:
            raise ValueError(f"review references unknown example {example_id!r}")
        for field in ("idea_id", "dimension", "rubric_version"):
            if review.get(field) != original.get(field):
                raise ValueError(f"review {example_id} changed immutable field {field}")
        if review.get("evidence") != original.get("evidence"):
            raise ValueError(f"review {example_id} changed supplied evidence")
        updated = dict(original)
        for field in REVIEW_FIELDS:
            updated[field] = review.get(field)
        by_id[example_id] = updated
        merged += 1
    return [by_id[str(item["example_id"])] for item in master], merged


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge signed review records into a master dataset.")
    parser.add_argument("master", type=Path)
    parser.add_argument("reviews", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result, count = merge_reviews(read_jsonl(args.master), read_jsonl(args.reviews))
    write_jsonl(args.output, result)
    print(f"merged {count} signed reviews into {args.output}")


if __name__ == "__main__":
    main()
