"""Audit corrected Track B source forms before numeric M11 inputs are locked."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


DIMENSIONS = {"Demand and pain", "Competition", "Differentiation", "Feasibility", "Risk", "Learning"}


def check_case(path: Path) -> tuple[dict, list[str]]:
    text = path.read_text(encoding="utf-8-sig")
    case = path.stem
    errors = []
    if f"- Case ID: `{case}`" not in text:
        errors.append(f"{case}: ID mismatch")
    if "No verdict assigned" not in text:
        errors.append(f"{case}: verdict status not blank")
    if "28 hours per week each" not in text:
        errors.append(f"{case}: expected confirmed team profile missing")
    if not re.search(r"^- Estimated build hours: \d+-\d+ hours", text, re.M):
        errors.append(f"{case}: missing numeric build-hour range")
    source_section = text.split("## Source register", 1)[-1].split("## Dimension support", 1)[0]
    source_rows = []
    for line in source_section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) >= 7 and re.fullmatch(r"`[a-z][a-z0-9_]+`", cells[1]):
            source_rows.append({"id": cells[1].strip("`"), "publisher": cells[2], "url": cells[3]})
    if len(source_rows) < 2 or len({r["url"] for r in source_rows}) != len(source_rows):
        errors.append(f"{case}: fewer than two unique source URLs")
    support_section = text.split("## Dimension support", 1)[-1]
    support = {}
    for line in support_section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) >= 5 and cells[1] in DIMENSIONS:
            support[cells[1]] = cells[2]
    if set(support) != DIMENSIONS:
        errors.append(f"{case}: missing/duplicate dimension support")
    ids = {row["id"] for row in source_rows} | {"team_profile_confirmed"}
    unknown = {id_ for entry in support.values() for id_ in re.findall(r"`([^`]+)`", entry)} - ids
    if unknown:
        errors.append(f"{case}: unknown evidence IDs {sorted(unknown)}")
    claimed_platforms = re.search(r"^- Distinct publisher platform count: (\d+)", text, re.M)
    platform_count = int(claimed_platforms.group(1)) if claimed_platforms else None
    if platform_count is None:
        errors.append(f"{case}: missing platform count")
    result = {
        "case_id": case,
        "source_documents": len(source_rows),
        "source_ids": [row["id"] for row in source_rows],
        "source_urls": [row["url"] for row in source_rows],
        "claimed_publisher_platforms": platform_count,
        "unsupported_dimensions": sorted(dim for dim, entry in support.items() if entry == "unsupported"),
        "evidence_gate_can_pass": len(source_rows) >= 3 and (platform_count or 0) >= 2,
    }
    return result, errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases, errors = [], []
    expected = [f"holdout_{i:02d}" for i in range(1, 13)]
    actual = sorted(path.stem for path in args.source_dir.glob("holdout_*.md"))
    if actual != expected:
        errors.append(f"Expected {expected}, found {actual}")
    for case in expected:
        path = args.source_dir / f"{case}.md"
        if path.exists():
            result, issues = check_case(path)
            cases.append(result)
            errors.extend(issues)
    report = {
        "cases": len(cases), "external_source_documents": sum(r["source_documents"] for r in cases),
        "gate_pass_candidates": sum(r["evidence_gate_can_pass"] for r in cases),
        "case_results": cases, "errors": errors,
        "numeric_inputs_locked": False, "human_verdicts_present": False,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("cases", "external_source_documents", "gate_pass_candidates", "errors")}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
