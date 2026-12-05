from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


DIMENSIONS = (
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
    return records


def write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def example_id(idea_id: str, dimension: str) -> str:
    digest = hashlib.sha256(f"{idea_id}:{dimension}".encode()).hexdigest()[:16]
    return f"score_{digest}"


def training_messages(record: dict[str, Any]) -> list[dict[str, str]]:
    payload = {
        "dimension": record["dimension"],
        "idea": record["idea"],
        "profile": record.get("profile", {}),
        "evidence": record["evidence"],
        "features": record.get("features", {}),
        "rubric_version": record["rubric_version"],
    }
    answer = {
        "dimension": record["dimension"],
        "score": record["score"],
        "confidence": record["confidence"],
        "evidence_ids": record["evidence_ids"],
        "reason": record["reason"],
        "rubric_version": record["rubric_version"],
        "abstained": False,
    }
    return [
        {
            "role": "system",
            "content": "Score one startup idea dimension. Return only valid JSON and cite only supplied evidence IDs.",
        },
        {"role": "user", "content": json.dumps(payload, sort_keys=True)},
        {"role": "assistant", "content": json.dumps(answer, sort_keys=True)},
    ]


@dataclass(frozen=True)
class ValidationReport:
    examples: int
    reviewed: int
    ideas: int
    errors: tuple[str, ...]

    @property
    def ready(self) -> bool:
        return not self.errors


def validate_records(
    records: list[dict[str, Any]],
    *,
    minimum_examples: int = 300,
    minimum_reviewed: int = 60,
    tuning_idea_ids: set[str] | None = None,
) -> ValidationReport:
    errors: list[str] = []
    reviewed = 0
    ideas: set[str] = set()
    dimensions: set[str] = set()
    score_levels: set[int] = set()
    seen_ids: set[str] = set()
    tuning_idea_ids = tuning_idea_ids or set()

    for index, record in enumerate(records, 1):
        prefix = f"record {index}"
        if not isinstance(record, dict):
            errors.append(f"{prefix}: expected a JSON object")
            continue
        required = {
            "example_id", "idea_id", "dimension", "score", "confidence",
            "evidence", "evidence_ids", "reason", "rubric_version", "human_checked",
        }
        missing = sorted(required - record.keys())
        if missing:
            errors.append(f"{prefix}: missing {', '.join(missing)}")
            continue
        eid = str(record["example_id"])
        if eid in seen_ids:
            errors.append(f"{prefix}: duplicate example_id {eid}")
        seen_ids.add(eid)
        idea_id = str(record["idea_id"])
        ideas.add(idea_id)
        if idea_id in tuning_idea_ids:
            errors.append(f"{prefix}: idea {idea_id} overlaps the rubric-tuning set")
        dimension = str(record["dimension"])
        dimensions.add(dimension)
        if dimension not in DIMENSIONS:
            errors.append(f"{prefix}: unknown dimension {dimension}")
        score = record["score"]
        if not isinstance(score, (int, float)) or isinstance(score, bool) or not 0 <= score <= 5:
            errors.append(f"{prefix}: score must be between 0 and 5")
        else:
            score_levels.add(round(float(score)))
        confidence = record["confidence"]
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
            errors.append(f"{prefix}: confidence must be between 0 and 1")
        supplied = {str(item.get("evidence_id", "")) for item in record["evidence"]}
        cited = {str(item) for item in record["evidence_ids"]}
        if not cited or "" in cited or not cited.issubset(supplied):
            errors.append(f"{prefix}: evidence_ids must cite supplied evidence")
        if record["human_checked"]:
            reviewed += 1
            if not record.get("reviewed_by") or not record.get("reviewed_at"):
                errors.append(f"{prefix}: reviewed records require reviewer and timestamp")

    if len(records) < minimum_examples:
        errors.append(f"dataset has {len(records)} examples; at least {minimum_examples} required")
    if reviewed < minimum_reviewed:
        errors.append(f"dataset has {reviewed} human-reviewed examples; at least {minimum_reviewed} required")
    missing_dimensions = sorted(set(DIMENSIONS) - dimensions)
    if missing_dimensions:
        errors.append(f"missing dimensions: {', '.join(missing_dimensions)}")
    missing_levels = sorted(set(range(6)) - score_levels)
    if missing_levels:
        errors.append(f"missing rounded score levels: {missing_levels}")
    return ValidationReport(len(records), reviewed, len(ideas), tuple(errors))


def split_by_idea(
    records: list[dict[str, Any]], *, test_fraction: float = 0.2, seed: int = 42
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    idea_ids = sorted({str(record["idea_id"]) for record in records})
    random.Random(seed).shuffle(idea_ids)
    test_count = max(1, round(len(idea_ids) * test_fraction)) if len(idea_ids) > 1 else 0
    test_ids = set(idea_ids[:test_count])
    reviewed_ids = {
        str(record["idea_id"]) for record in records if record.get("human_checked")
    }
    if test_ids and reviewed_ids and not test_ids.intersection(reviewed_ids):
        reviewed_train_id = next(item for item in idea_ids if item in reviewed_ids)
        replacement = next(iter(test_ids))
        test_ids.remove(replacement)
        test_ids.add(reviewed_train_id)
    train, test = [], []
    for record in records:
        copy = dict(record)
        copy["split"] = "test" if str(record["idea_id"]) in test_ids else "train"
        copy["messages"] = training_messages(copy)
        (test if copy["split"] == "test" else train).append(copy)
    return train, test


def mark_reviewed(
    record: dict[str, Any], *, reviewer: str, score: float | None = None,
    confidence: float | None = None, reason: str | None = None,
) -> dict[str, Any]:
    if not reviewer.strip():
        raise ValueError("reviewer is required")
    updated = dict(record)
    if score is not None:
        if not 0 <= score <= 5:
            raise ValueError("score must be between 0 and 5")
        updated["score"] = score
    if confidence is not None:
        if not 0 <= confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        updated["confidence"] = confidence
    if reason is not None:
        updated["reason"] = reason
    updated.update(
        human_checked=True,
        reviewed_by=reviewer.strip(),
        reviewed_at=datetime.now(timezone.utc).isoformat(),
    )
    return updated
