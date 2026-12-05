"""Audit a submitted Track A review ZIP without accepting draft scores as labels.

Usage: python -m jobs.finetune.audit_next_track_a <zip> [output-directory]
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath


CASES = [f"scorer_{n:02d}" for n in range(1, 7)]
DIMENSIONS = (
    "demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"
)
REVIEWERS = ("m-abdullah-scores.md", "m-umar-scores.md")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_members(archive: zipfile.ZipFile) -> dict[str, bytes]:
    if archive.testzip() is not None:
        raise ValueError("ZIP integrity check failed")
    members = {}
    for info in archive.infolist():
        path = PurePosixPath(info.filename.replace("\\", "/"))
        if path.is_absolute() or ".." in path.parts or not path.parts:
            raise ValueError(f"Unsafe ZIP path: {info.filename}")
        if info.is_dir():
            continue
        name = str(path)
        if name in members:
            raise ValueError(f"Duplicate ZIP member: {name}")
        members[name] = archive.read(info)
    return members


def source_ids(content: str) -> set[str]:
    register = content.split("## Source register", 1)[-1].split("## Dimension support", 1)[0]
    ids = set(re.findall(r"^\|\s*`([a-z][a-z0-9_]*)`\s*\|", register, re.M))
    ids.update(re.findall(r"^- Confirmed human evidence:\s*`([a-z][a-z0-9_]*)`", content, re.M))
    return ids


def parse_review(content: str, ids_by_case: dict[str, set[str]]) -> tuple[dict, list[str]]:
    errors = []
    decisions: dict[str, dict[str, int | None]] = {}
    blocks = re.findall(r"^## Case `([^`]+)`\s*\n(.*?)(?=^## Case `|\Z)", content, re.M | re.S)
    if sorted(case for case, _ in blocks) != CASES:
        errors.append("Expected exactly six unique scorer_01..scorer_06 case blocks")
    for case, block in blocks:
        if case not in ids_by_case:
            continue
        rows = {}
        for line in block.splitlines():
            parts = [part.strip() for part in line.split("|")]
            if len(parts) < 7 or parts[1] not in DIMENSIONS:
                continue
            dim, raw, confidence, evidence, reason = parts[1:6]
            if dim in rows:
                errors.append(f"{case}/{dim}: duplicate row")
            if not reason or "[reason]" in reason:
                errors.append(f"{case}/{dim}: missing reason")
            if raw == "Abstain":
                if confidence not in ("", "—", "-", "N/A", "�") or evidence not in ("", "—", "-", "N/A", "�"):
                    errors.append(f"{case}/{dim}: abstain contains confidence or citation")
                rows[dim] = None
                continue
            try:
                score = int(raw)
                conf = float(confidence)
            except ValueError:
                errors.append(f"{case}/{dim}: invalid score or confidence")
                continue
            if not 0 <= score <= 5 or not 0 <= conf <= 1:
                errors.append(f"{case}/{dim}: score/confidence out of range")
            citations = set(re.findall(r"`([^`]+)`", evidence))
            if not citations or not citations <= ids_by_case[case]:
                errors.append(f"{case}/{dim}: missing/unknown citation: {evidence}")
            rows[dim] = score
        if set(rows) != set(DIMENSIONS):
            errors.append(f"{case}: missing dimension rows: {sorted(set(DIMENSIONS) - set(rows))}")
        decisions[case] = rows
    return decisions, errors


def audit(zip_path: Path, output_dir: Path) -> dict:
    with zipfile.ZipFile(zip_path) as archive:
        files = safe_members(archive)
    required = [f"track-A/{name}" for name in (*REVIEWERS, "consensus.md")]
    required += [f"track-A/sources/{case}.md" for case in CASES]
    missing = [name for name in required if name not in files]
    if missing:
        raise ValueError(f"Required files missing: {missing}")
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(zip_path, output_dir / "submitted.zip")
    for name, data in files.items():
        target = output_dir / "extracted" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    ids = {case: source_ids(files[f"track-A/sources/{case}.md"].decode("utf-8-sig")) for case in CASES}
    results = {}
    errors = []
    for reviewer in REVIEWERS:
        content = files[f"track-A/{reviewer}"].decode("utf-8-sig")
        decisions, issues = parse_review(content, ids)
        results[reviewer] = decisions
        errors += [f"{reviewer}: {issue}" for issue in issues]
    first, second = (results[name] for name in REVIEWERS)
    differences = [f"{case}/{dim}" for case in CASES for dim in DIMENSIONS
                   if first.get(case, {}).get(dim) != second.get(case, {}).get(dim)]
    score_counts = {name: dict(sorted(Counter(
        score for rows in results[name].values() for score in rows.values() if score is not None
    ).items())) for name in REVIEWERS}
    abstains = {name: sum(score is None for rows in results[name].values() for score in rows.values())
                for name in REVIEWERS}
    consensus = files["track-A/consensus.md"].decode("utf-8-sig")
    consensus_rows = [line for line in consensus.splitlines() if re.match(r"^\| `scorer_\d\d` \|", line)]
    declared = set()
    for line in consensus_rows:
        parts = [part.strip() for part in line.split("|")]
        declared.add(f"{parts[1].strip('`')}/{parts[2]}")
    if declared != set(differences):
        errors.append(f"Consensus disagreement list mismatch: missing={sorted(set(differences)-declared)}, extra={sorted(declared-set(differences))}")
    draft_disclosures = all(
        "not M " in files[f"track-A/{name}"].decode("utf-8-sig")
        and "human attestation" in files[f"track-A/{name}"].decode("utf-8-sig")
        and "Human signature required" in files[f"track-A/{name}"].decode("utf-8-sig")
        for name in REVIEWERS
    )
    consensus_unconfirmed = "No human consensus meeting recorded" in consensus and "Human signature and date required" in consensus
    replacement_char_files = [name for name, data in files.items()
                              if name.startswith("track-A/") and "\ufffd" in data.decode("utf-8-sig")]
    assumed_profile_cases = [case for case in CASES if "Team profile: Assumed" in files[f"track-A/sources/{case}.md"].decode("utf-8-sig")]
    report = {
        "submitted_zip": str(zip_path), "zip_sha256": digest(zip_path.read_bytes()),
        "files_extracted": len(files), "source_ids_by_case": {k: sorted(v) for k, v in ids.items()},
        "score_counts_by_reviewer": score_counts, "abstains_by_reviewer": abstains,
        "score_disagreements": differences, "consensus_rows": len(consensus_rows),
        "ai_draft_disclosed": draft_disclosures, "human_consensus_unconfirmed": consensus_unconfirmed,
        "format_errors": errors, "replacement_char_files": replacement_char_files,
        "assumed_team_profile_cases": assumed_profile_cases,
        # A format audit cannot authenticate the people named in the files.
        # Human acceptance remains a separate, explicit step for every packet.
        "ready_for_training": False,
        "required_human_action": [
            "Both members verify/correct the six source forms and confirm the actual team profile and learning goals.",
            "Each member scores all six ideas afresh from a blank template and rubrics, without reading the other's sheet or these AI draft scores; record any prior AI-score exposure honestly, then sign/date the separate sheets.",
            "Revisit the six learning abstentions per reviewer using the confirmed team profile; retain abstain if still unsupported.",
            "Find a relevant risk source or retain the scorer_02 risk abstention.",
            "After both independent sheets are frozen, compare actual disagreements and jointly sign a new consensus record. The 14 rows here are only differences between AI drafts.",
        ],
    }
    (output_dir / "audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if draft_disclosures or consensus_unconfirmed:
        status = "The supplied sheets explicitly remain AI-assisted drafts and/or the consensus is unconfirmed. They cannot be treated as human-reviewed labels."
    else:
        status = "The supplied sheets state that the named members confirmed them. This format audit cannot verify who reviewed them, whether scores were formed independently, or whether the source forms were checked. Human acceptance remains a separate provenance decision."
    lines = ["# Track A submission audit", "", f"ZIP SHA256: `{report['zip_sha256']}`", "",
             f"Cases: {len(CASES)}; dimensions per reviewer: {len(CASES)*len(DIMENSIONS)}.",
             f"Score differences: {len(differences)}; consensus rows: {len(consensus_rows)}.",
             f"Abstains: Abdullah {abstains[REVIEWERS[0]]}, Umar {abstains[REVIEWERS[1]]}.",
             f"Format errors: {len(errors)}.", "", "## Status", "",
             status, "", "Training remains gated pending provenance and source review.",
             "", "## Required review", ""]
    if assumed_profile_cases:
        lines += [f"The source forms still call the team profile assumed in {len(assumed_profile_cases)} cases: {', '.join(assumed_profile_cases)}.", ""]
    if replacement_char_files:
        lines += ["The review sheets contain replacement characters (�) in abstain confidence/evidence cells. Replace them with em dashes when the people sign the corrected copies.", ""]
    lines += [f"{i}. {step}" for i, step in enumerate(report["required_human_action"], 1)]
    lines += ["", "## Score differences", ""] + [f"- `{item}`" for item in differences]
    if errors:
        lines += ["", "## Format errors", ""] + [f"- {item}" for item in errors]
    (output_dir / "audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    if len(sys.argv) not in (2, 3):
        raise SystemExit("Usage: python -m jobs.finetune.audit_next_track_a <zip> [output-directory]")
    target = Path(sys.argv[2]) if len(sys.argv) == 3 else Path("outputs/human-review-next/submitted-track-A")
    result = audit(Path(sys.argv[1]), target)
    print(json.dumps({k: result[k] for k in ("score_counts_by_reviewer", "abstains_by_reviewer", "score_disagreements", "consensus_rows", "format_errors", "ready_for_training")}, indent=2))


if __name__ == "__main__":
    main()
