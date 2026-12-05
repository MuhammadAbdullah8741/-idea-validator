from __future__ import annotations

import argparse
from pathlib import Path

from jobs.finetune.dataset import mark_reviewed, read_jsonl, write_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description="Explicitly sign off one corrected example.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("example_id")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--score", type=float)
    parser.add_argument("--confidence", type=float)
    parser.add_argument("--reason")
    args = parser.parse_args()
    records = read_jsonl(args.dataset)
    matches = [index for index, item in enumerate(records) if item.get("example_id") == args.example_id]
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one {args.example_id!r}; found {len(matches)}")
    index = matches[0]
    records[index] = mark_reviewed(
        records[index], reviewer=args.reviewer, score=args.score,
        confidence=args.confidence, reason=args.reason,
    )
    write_jsonl(args.dataset, records)
    print(f"reviewed {args.example_id} by {args.reviewer}")


if __name__ == "__main__":
    main()
