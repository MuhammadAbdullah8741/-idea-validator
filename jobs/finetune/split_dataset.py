from __future__ import annotations

import argparse
from pathlib import Path

from jobs.finetune.dataset import read_jsonl, split_by_idea, write_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description="Split records without leaking ideas across sets.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    train, test = split_by_idea(
        read_jsonl(args.dataset), test_fraction=args.test_fraction, seed=args.seed
    )
    write_jsonl(args.output_dir / "train.jsonl", train)
    write_jsonl(args.output_dir / "test.jsonl", test)
    print(f"train={len(train)} test={len(test)}")


if __name__ == "__main__":
    main()
