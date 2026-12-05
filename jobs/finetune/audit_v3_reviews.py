"""Audit two submitted reviewer workbooks without changing the training labels."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "outputs/scorer-review-v3"


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_review(path: Path, expected_name: str, cases: list[dict], rubrics: list[dict]) -> dict:
    book = load_workbook(path, read_only=True, data_only=True)
    if book.sheetnames != ["Review", "Evidence", "Rubrics"]:
        raise ValueError(f"Unexpected sheets in {path.name}: {book.sheetnames}")
    sheet = book["Review"]
    if sheet["B3"].value != expected_name:
        raise ValueError(f"Reviewer label mismatch in {path.name}")
    entries = []
    problems = []
    for offset, case in enumerate(cases, 5):
        case_id, idea, dimension, decision, score, confidence, cited, reason, status = (
            sheet.cell(offset, col).value for col in range(1, 10)
        )
        if (case_id, idea, dimension) != (
            case["case_id"], case["idea_name"], case["dimension"]
        ):
            problems.append(f"row {offset}: case identity changed")
        ids = [value.strip() for value in str(cited or "").split(",") if value.strip()]
        allowed = {item["evidence_id"] for item in case["evidence"]}
        if decision == "Score":
            if not isinstance(score, (int, float)) or score not in range(6):
                problems.append(f"row {offset}: score must be an integer 0–5")
            if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
                problems.append(f"row {offset}: confidence outside 0–1")
            if not ids or not set(ids).issubset(allowed):
                problems.append(f"row {offset}: invalid evidence IDs")
        elif decision == "Abstain":
            if score is not None or confidence is not None or ids:
                problems.append(f"row {offset}: abstain contains a score or citations")
        else:
            problems.append(f"row {offset}: decision missing or invalid")
        if not reason or not str(reason).strip():
            problems.append(f"row {offset}: reason missing")
        if status != "Complete":
            problems.append(f"row {offset}: status is not Complete")
        entries.append({
            "case_id": case_id, "idea_id": case["idea_id"], "dimension": dimension,
            "decision": decision, "score": score, "confidence": confidence,
            "evidence_ids": ids, "reason": reason,
        })

    evidence = book["Evidence"]
    expected_cards = [
        (case["case_id"], item["evidence_id"], item["source"], item["quote"], item["url"])
        for case in cases for item in case["evidence"]
    ]
    for offset, expected in enumerate(expected_cards, 5):
        actual = tuple(evidence.cell(offset, col).value for col in range(1, 6))
        if actual != expected:
            problems.append(f"Evidence row {offset} differs from package")
    rubric_sheet = book["Rubrics"]
    for offset, item in enumerate(rubrics, 5):
        expected = (item["dimension"], item["score"], item["anchor"], item["source"])
        actual = tuple(rubric_sheet.cell(offset, col).value for col in range(1, 5))
        if actual != expected:
            problems.append(f"Rubrics row {offset} differs from package")
    book.close()
    return {
        "file": str(path), "sha256": file_hash(path),
        "reviewer_label": expected_name, "entries": entries, "problems": problems,
    }


def audit(abdullah: Path, umar: Path) -> tuple[dict, list[dict]]:
    cases = json.loads((PACKAGE / "cases.json").read_text(encoding="utf-8"))
    rubrics = json.loads((PACKAGE / "rubrics.json").read_text(encoding="utf-8"))
    first = read_review(abdullah, "M Abdullah", cases, rubrics)
    second = read_review(umar, "M Umar", cases, rubrics)
    disagreements = []
    self_source_scores = []
    scores_by_dimension = defaultdict(set)
    consensus = []
    for left, right in zip(first["entries"], second["entries"]):
        if (left["decision"], left["score"]) != (right["decision"], right["score"]):
            disagreements.append(left["case_id"])
        if left["decision"] == right["decision"] == "Score" and left["score"] == right["score"]:
            scores_by_dimension[left["dimension"]].add(left["score"])
            self_id = f"{left['idea_id']}#c0"
            if left["evidence_ids"] == [self_id] and right["evidence_ids"] == [self_id]:
                self_source_scores.append(left["case_id"])
        consensus.append({
            "case_id": left["case_id"], "idea_id": left["idea_id"],
            "dimension": left["dimension"],
            "decision": left["decision"] if left["decision"] == right["decision"] else None,
            "score": left["score"] if left["score"] == right["score"] else None,
            "m_abdullah": {key: left[key] for key in ("decision", "score", "confidence", "evidence_ids", "reason")},
            "m_umar": {key: right[key] for key in ("decision", "score", "confidence", "evidence_ids", "reason")},
            "review_status": (
                "agreed_abstain" if left["decision"] == right["decision"] == "Abstain"
                else "agreed_self_source_score" if left["decision"] == right["decision"] == "Score"
                and left["score"] == right["score"] and
                left["evidence_ids"] == right["evidence_ids"] == [f"{left['idea_id']}#c0"]
                else "agreed_score" if left["decision"] == right["decision"] == "Score"
                and left["score"] == right["score"] else "disagreement"
            ),
        })
    decisions = Counter(row["decision"] for row in first["entries"])
    report = {
        "cases": len(cases), "ideas": len({case["idea_id"] for case in cases}),
        "reviewers": [{key: value for key, value in result.items() if key != "entries"}
                      for result in (first, second)],
        "decision_counts_each": dict(decisions),
        "decision_or_score_disagreements": disagreements,
        "agreed_scored_rows": sum(
            left["decision"] == right["decision"] == "Score" and left["score"] == right["score"]
            for left, right in zip(first["entries"], second["entries"])
        ),
        "agreed_score_values_by_dimension": {
            dimension: sorted(values) for dimension, values in sorted(scores_by_dimension.items())
        },
        "scored_rows_citing_only_idea_source": self_source_scores,
        "ready_for_retraining": (
            not first["problems"] and not second["problems"] and not disagreements
            and len({score for values in scores_by_dimension.values() for score in values}) > 1
            and not self_source_scores
        ),
        "identity_note": "Workbook reviewer labels do not independently verify who completed them.",
    }
    return report, consensus


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("abdullah", type=Path)
    parser.add_argument("umar", type=Path)
    args = parser.parse_args()
    report, consensus = audit(args.abdullah, args.umar)
    output = PACKAGE / "review-audit.json"
    consensus_output = PACKAGE / "consensus-reviews.jsonl"
    consensus_output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in consensus),
        encoding="utf-8",
    )
    report["consensus_file"] = str(consensus_output.relative_to(ROOT))
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
