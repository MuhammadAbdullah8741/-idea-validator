"""Compare an isolated GO threshold candidate against labelled verdict sets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.cases import VERDICTS, read_cases, validate_cases
from services.api.app import verdict_engine
from services.api.app.models import ValidateRequest


def evaluate_set(path: Path, go_threshold: float) -> dict:
    cases = read_cases(path)
    validate_cases(cases)
    checked = [case for case in cases if case.get("human_checked")]
    verdict_engine.T_GO = go_threshold
    matrix = {human: {actual: 0 for actual in VERDICTS} for human in VERDICTS}
    rows = []
    for case in checked:
        validation = ValidateRequest.model_validate(case["validation"])
        result = verdict_engine.evaluate(validation, run_id=f"threshold_{case['case_id']}")
        human, actual = case["human_verdict"], result.verdict.value
        matrix[human][actual] += 1
        rows.append({"case_id": case["case_id"], "human": human, "m11": actual,
                     "score": result.score, "gate_reason": result.gates.reason})
    correct = sum(matrix[label][label] for label in VERDICTS)
    return {
        "cases": len(checked), "agreement": round(correct / len(checked), 4),
        "false_go_count": sum(matrix[label]["GO"] for label in VERDICTS if label != "GO"),
        "human_no_go_called_go": matrix["NO-GO"]["GO"],
        "confusion_matrix": matrix, "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare GO thresholds without changing deployment")
    parser.add_argument("--real-cases", type=Path, default=Path("eval/real_evidence/verdict_cases.json"))
    parser.add_argument("--behavior-cases", type=Path, default=Path("eval/verdict_cases.json"))
    parser.add_argument("--candidate-go", type=float, default=80)
    parser.add_argument("--output", type=Path, default=Path("eval/results/verdict-threshold-candidate-80.json"))
    args = parser.parse_args()
    current_go = verdict_engine.T_GO
    assert verdict_engine.T_NO < args.candidate_go <= 100
    result = {
        "current_go": current_go, "candidate_go": args.candidate_go,
        "real_source_before": evaluate_set(args.real_cases, current_go),
        "real_source_candidate": evaluate_set(args.real_cases, args.candidate_go),
        "synthetic_behavior_before": evaluate_set(args.behavior_cases, current_go),
        "synthetic_behavior_candidate": evaluate_set(args.behavior_cases, args.candidate_go),
        "deployment_changed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: {"cases": value["cases"], "agreement": value["agreement"],
                             "false_go_count": value["false_go_count"]}
                      for key, value in result.items() if isinstance(value, dict)}, indent=2))


if __name__ == "__main__":
    main()
