"""Combine independently measured base, tuned and hosted held-out runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jobs.finetune.evaluate_hosted_openai import reviewed_records


def merge(test_file: Path, local_file: Path, hosted_file: Path) -> dict:
    expected = {record["example_id"] for record in reviewed_records(test_file)}
    if not expected:
        raise ValueError("no human-reviewed held-out examples")
    local = json.loads(local_file.read_text(encoding="utf-8"))
    hosted = json.loads(hosted_file.read_text(encoding="utf-8"))
    if (
        local.get("prompt_format") != "compact four-evidence, 160-character quotes; identical for both models"
        or hosted.get("prompt_format") != "compact-v1"
    ):
        raise ValueError("local and hosted reports must use the same compact v1 prompt")
    if local.get("max_new_tokens") != hosted.get("max_output_tokens"):
        raise ValueError("local and hosted output token limits differ")
    local_results = {item["model"]: item for item in local["results"]}
    if set(local_results) != {"base", "finetuned"}:
        raise ValueError("local report needs base and finetuned results")
    for name in ("base", "finetuned"):
        ids = [row["example_id"] for row in local["details"] if row["model"] == name]
        if len(ids) != len(expected) or set(ids) != expected:
            raise ValueError(f"{name} was not evaluated on the complete reviewed set")
    hosted_ids = [row["example_id"] for row in hosted["details"]]
    if len(hosted_ids) != len(expected) or set(hosted_ids) != expected:
        raise ValueError("hosted model was not evaluated on the complete reviewed set")
    if hosted.get("reviewed_examples") != len(expected):
        raise ValueError("hosted report reviewed-example count differs")
    return {
        "dataset": str(test_file), "reviewed_examples": len(expected),
        "prompt_format": "compact-v1", "max_output_tokens": local["max_new_tokens"],
        "results": [local_results["base"], local_results["finetuned"], hosted["result"]],
        "hosted_model": hosted["model"],
        "hosted_cost_is_estimate": hosted["cost_is_estimate"],
        "hosted_pricing_reference": hosted["pricing_reference"],
        "source_reports": [str(local_file), str(hosted_file)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("local_file", type=Path)
    parser.add_argument("hosted_file", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = merge(args.test_file, args.local_file, args.hosted_file)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
