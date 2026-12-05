"""Audit two submitted verdict sheets and import consensus onto locked M11 inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from eval.cases import VERDICTS, validate_cases


EXPECTED = {f"holdout_{n:02d}" for n in range(1, 13)}


def sheet(path: Path, source_ids: dict[str, set[str]]) -> dict[str, str]:
    text = path.read_text(encoding="utf-8-sig")
    blocks = re.findall(r"^## Case (holdout_\d{2})\s*\n(.*?)(?=^## Case |\Z)", text, re.M | re.S)
    if {case for case, _ in blocks} != EXPECTED or len(blocks) != 12:
        raise ValueError(f"Missing or duplicate cases in {path}")
    labels = {}
    for case, body in blocks:
        match = re.search(r"^- Verdict: (GO|PIVOT|NO-GO|INSUFFICIENT_EVIDENCE)$", body, re.M)
        if not match:
            raise ValueError(f"Missing verdict: {case} in {path}")
        if not re.search(r"^- Reason tied to sources and profile: .{35,}$", body, re.M):
            raise ValueError(f"Missing specific reason: {case} in {path}")
        cited = re.search(r"^- Evidence IDs relied on: (.+)$", body, re.M)
        if not cited:
            raise ValueError(f"Missing citations: {case} in {path}")
        ids = {part.strip().strip("`") for part in cited.group(1).split(",")}
        if ids - source_ids[case]:
            raise ValueError(f"Unknown cited IDs in {case}: {ids-source_ids[case]}")
        if not re.search(r"^- Reviewer confirmation: .+$", body, re.M):
            raise ValueError(f"Missing confirmation: {case} in {path}")
        labels[case] = match.group(1)
    return labels


def consensus(path: Path) -> tuple[dict[str, str], set[str]]:
    text = path.read_text(encoding="utf-8-sig")
    labels, disagreements = {}, set()
    for line in text.splitlines():
        cells = [part.strip() for part in line.split("|")]
        if len(cells) < 4 or not re.fullmatch(r"holdout_\d{2}", cells[1]):
            continue
        case = cells[1]
        if case in labels:
            raise ValueError(f"Duplicate consensus case: {case}")
        if len(cells) >= 8:  # disagreement table
            match = re.match(r"^(GO|PIVOT|NO-GO|INSUFFICIENT_EVIDENCE)\b", cells[5])
            disagreements.add(case)
        else:  # identical-decision table
            match = re.match(r"^(GO|PIVOT|NO-GO|INSUFFICIENT_EVIDENCE)$", cells[2])
        if not match:
            raise ValueError(f"Missing consensus verdict: {case}")
        labels[case] = match.group(1)
    if set(labels) != EXPECTED:
        raise ValueError(f"Consensus IDs mismatch: {sorted(EXPECTED-set(labels))}")
    if "M Abdullah confirmation:" not in text or "M Umar confirmation:" not in text:
        raise ValueError("Missing consensus confirmation")
    return labels, disagreements


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review_dir", type=Path)
    parser.add_argument("locked_inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    locked_bytes = args.locked_inputs.read_bytes()
    locked = json.loads(locked_bytes)
    if locked.get("human_verdicts_included") or len(locked.get("cases", [])) != 12:
        raise ValueError("Locked inputs are invalid or contain human labels")
    ids = {case["case_id"]: {
        id_ for score in case["validation"]["scores"] for id_ in score["evidence_ids"]
    } | {"team_profile_confirmed"} for case in locked["cases"]}
    # Reviewers may cite a checked source that the deterministic fallback did
    # not select for one of its dimension scores. Read the frozen source forms.
    source_dir = args.locked_inputs.parent.parent / "outputs/human-review-next/submitted-first-scorer-track-B/extracted/first-submission/track-B/sources"
    for case in EXPECTED:
        source_text = (source_dir / f"{case}.md").read_text(encoding="utf-8-sig")
        ids[case] |= set(re.findall(r"\| `([a-z][a-z0-9_]+)` \|", source_text))
    abdullah = sheet(args.review_dir / "m-abdullah-verdicts.md", ids)
    umar = sheet(args.review_dir / "m-umar-verdicts.md", ids)
    agreed, disagreements = consensus(args.review_dir / "consensus.md")
    actual_disagreements = {case for case in EXPECTED if abdullah[case] != umar[case]}
    if disagreements != actual_disagreements:
        raise ValueError(f"Disagreement table mismatch: {disagreements ^ actual_disagreements}")
    for case in EXPECTED-disagreements:
        if agreed[case] != abdullah[case]:
            raise ValueError(f"Identical review changed at consensus: {case}")
    cases = [{
        **case, "human_verdict": agreed[case["case_id"]], "human_checked": True,
        "labelled_by": "M Abdullah and M Umar (submitted consensus)",
        "labelled_at": "2026-12-05",
        "label_notes": "See archived Track B consensus and independent sheets.",
    } for case in locked["cases"]]
    validate_cases(cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "cases": len(cases), "disagreements": sorted(disagreements),
        "consensus_counts": {label: list(agreed.values()).count(label) for label in VERDICTS},
        "locked_inputs_sha256": hashlib.sha256(locked_bytes).hexdigest(),
    }, indent=2))


if __name__ == "__main__":
    main()
