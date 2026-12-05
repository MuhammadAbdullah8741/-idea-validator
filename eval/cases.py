from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


VERDICTS = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")
DIMENSIONS = {
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
}


def read_cases(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("verdict cases must be a JSON list")
    return payload


def validate_cases(cases: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    for index, case in enumerate(cases):
        case_id = str(case.get("case_id", "")).strip()
        if not case_id or case_id == "replace-with-case-id":
            raise ValueError(f"case {index}: case_id is required")
        if case_id in seen:
            raise ValueError(f"case {index}: duplicate case_id {case_id!r}")
        seen.add(case_id)
        validation = case.get("validation")
        if not isinstance(validation, dict):
            raise ValueError(f"case {case_id}: validation object is required")
        scores = validation.get("scores")
        if not isinstance(scores, list):
            raise ValueError(f"case {case_id}: validation.scores must be a list")
        dimensions = {item.get("dimension") for item in scores if isinstance(item, dict)}
        if len(scores) != 6 or dimensions != DIMENSIONS:
            raise ValueError(
                f"case {case_id}: exactly one score for each dimension is required"
            )
        if case.get("human_checked"):
            if case.get("human_verdict") not in VERDICTS:
                raise ValueError(f"case {case_id}: reviewed verdict is invalid")
            for field in ("labelled_by", "labelled_at", "label_notes"):
                if not str(case.get(field, "")).strip():
                    raise ValueError(f"case {case_id}: reviewed case requires {field}")


def mark_reviewed(
    cases: list[dict[str, Any]],
    case_id: str,
    *,
    reviewer: str,
    verdict: str,
    notes: str,
) -> list[dict[str, Any]]:
    if not reviewer.strip() or not notes.strip():
        raise ValueError("reviewer and review notes are required")
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    updated = deepcopy(cases)
    matches = [item for item in updated if item.get("case_id") == case_id]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one case named {case_id!r}")
    matches[0].update(
        human_verdict=verdict,
        human_checked=True,
        labelled_by=reviewer.strip(),
        labelled_at=datetime.now(timezone.utc).isoformat(),
        label_notes=notes.strip(),
    )
    validate_cases(updated)
    return updated


def write_cases(path: Path, cases: list[dict[str, Any]]) -> None:
    path.write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
