from __future__ import annotations

import argparse
import json
from pathlib import Path

from jobs.finetune.dataset import read_jsonl, validate_records


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate scorer training-data readiness.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--tuning-ideas", type=Path)
    parser.add_argument("--minimum-examples", type=int, default=300)
    parser.add_argument("--minimum-reviewed", type=int, default=60)
    args = parser.parse_args()
    tuning_ids = set()
    if args.tuning_ideas:
        tuning_ids = {str(item) for item in json.loads(args.tuning_ideas.read_text(encoding="utf-8"))}
    report = validate_records(
        read_jsonl(args.dataset),
        minimum_examples=args.minimum_examples,
        minimum_reviewed=args.minimum_reviewed,
        tuning_idea_ids=tuning_ids,
    )
    print(json.dumps({"ready": report.ready, **report.__dict__}, indent=2))
    return 0 if report.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
