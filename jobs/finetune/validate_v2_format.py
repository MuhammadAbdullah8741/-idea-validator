"""Preflight v2 prompt/completion lengths, citations, and grouped splits."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jobs.finetune.sft_v2_format import prompt_and_answer


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_file", type=Path)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("tokenizer_path")
    args = parser.parse_args()
    from transformers import AutoTokenizer

    train, test = read(args.train_file), read(args.test_file)
    if {r["idea_id"] for r in train} & {r["idea_id"] for r in test}:
        raise ValueError("Train/test idea leakage")
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer_path)
    lengths = []
    for record in train:
        prompt, completion = prompt_and_answer(record, tokenizer)
        length = len(tokenizer(prompt + completion, add_special_tokens=False).input_ids)
        lengths.append(length)
        if length > 1024:
            raise ValueError(f"Truncated answer risk for {record['example_id']}: {length} tokens")
        answer = json.loads(completion.removesuffix(tokenizer.eos_token))
        allowed = {item["evidence_id"] for item in record["evidence"][:4]}
        if not answer["evidence_ids"] or not set(answer["evidence_ids"]).issubset(allowed):
            raise ValueError(f"Invalid compacted citations for {record['example_id']}")
        if answer["score"] != record["score"]:
            raise ValueError(f"Score changed for {record['example_id']}")
    ideas = sorted({record["idea_id"] for record in train})
    validation_ids = set(ideas[::10])
    report = {
        "train_examples": sum(r["idea_id"] not in validation_ids for r in train),
        "validation_examples": sum(r["idea_id"] in validation_ids for r in train),
        "test_examples": len(test),
        "reviewed_test_examples": sum(r.get("human_checked", False) for r in test),
        "train_ideas": len(ideas) - len(validation_ids),
        "validation_ideas": len(validation_ids),
        "max_tokens": max(lengths),
        "over_limit": sum(length > 1024 for length in lengths),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
