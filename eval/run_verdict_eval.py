from __future__ import annotations

import argparse
import json
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from eval.cases import VERDICTS, read_cases, validate_cases



def post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def evaluate(cases: list[dict[str, Any]], verdict_url: str) -> dict[str, Any]:
    checked = [item for item in cases if item.get("human_checked")]
    if not checked:
        raise ValueError("at least one human-checked verdict case is required")
    matrix = {expected: {actual: 0 for actual in VERDICTS} for expected in VERDICTS}
    mismatches = []
    for case in checked:
        response = post_json(
            f"{verdict_url.rstrip('/')}/verdict",
            {
                "idea_id": case["case_id"], "run_id": f"eval_{case['case_id']}",
                "version": 1, "validation": case["validation"],
            },
        )
        expected, actual = case["human_verdict"], response["verdict"]
        matrix[expected][actual] += 1
        if expected != actual:
            mismatches.append({"case_id": case["case_id"], "human": expected, "system": actual})
    total = len(checked)
    correct = sum(matrix[value][value] for value in VERDICTS)
    false_go = sum(
        matrix[expected]["GO"] for expected in VERDICTS if expected != "GO"
    )
    return {
        "cases": total, "agreement": round(correct / total, 4),
        "false_go_count": false_go, "human_no_go_called_go": matrix["NO-GO"]["GO"],
        "confusion_matrix": matrix,
        "mismatches": mismatches,
        "human_labels_by": dict(Counter(item["labelled_by"] for item in checked)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate M11 against human verdict labels.")
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verdict-url", default="http://localhost:8007")
    args = parser.parse_args()
    cases = read_cases(args.cases)
    validate_cases(cases)
    report = evaluate(cases, args.verdict_url)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
