from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

from jobs.finetune.dataset import DIMENSIONS, read_jsonl, write_jsonl


def select_review_queue(
    records: list[dict[str, Any]], per_dimension: int = 10
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for dimension in DIMENSIONS:
        candidates = [item for item in records if item.get("dimension") == dimension]
        buckets: dict[int, deque[dict[str, Any]]] = defaultdict(deque)
        for item in sorted(candidates, key=lambda value: str(value["example_id"])):
            buckets[round(float(item["score"]))].append(item)
        levels = sorted(buckets)
        while len([item for item in selected if item["dimension"] == dimension]) < per_dimension:
            progressed = False
            for level in levels:
                if buckets[level]:
                    copy = dict(buckets[level].popleft())
                    copy["review_order"] = len(selected) + 1
                    selected.append(copy)
                    progressed = True
                    if len([item for item in selected if item["dimension"] == dimension]) >= per_dimension:
                        break
            if not progressed:
                break
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a balanced, unsigned human-review queue.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-dimension", type=int, default=10)
    args = parser.parse_args()
    queue = select_review_queue(read_jsonl(args.dataset), args.per_dimension)
    write_jsonl(args.output, queue)
    dimensions = Counter(item["dimension"] for item in queue)
    levels = Counter(round(float(item["score"])) for item in queue)
    print(f"wrote {len(queue)} unsigned review records to {args.output}")
    print(f"dimensions={dict(sorted(dimensions.items()))}")
    print(f"draft_score_levels={dict(sorted(levels.items()))}")


if __name__ == "__main__":
    main()
