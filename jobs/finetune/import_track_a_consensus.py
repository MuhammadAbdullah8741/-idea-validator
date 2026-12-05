"""Import the user-confirmed Track A consensus as separate scorer training rows."""

from __future__ import annotations

import hashlib
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from jobs.finetune.dataset import (
    DIMENSIONS, example_id, read_jsonl, training_messages, validate_records, write_jsonl,
)
from jobs.finetune.score_only_format import reviewed_split


ROOT = Path(__file__).resolve().parents[2]
SUBMISSION = ROOT / "outputs/human-review-next/submitted-track-A-v2"
INPUT = SUBMISSION / "extracted/track-A"
OUTPUT = ROOT / "jobs/finetune/datasets/reviewed-track-A-consensus.jsonl"
COMBINED = ROOT / "jobs/finetune/datasets/reviewed-scoreonly-v3-train.jsonl"
MANIFEST = ROOT / "outputs/human-review-next/track-A-import-manifest.json"


def fields(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8-sig")
    return dict(re.findall(r"^- ([^:]+): (.*)$", text, re.M))


def parse_sources(path: Path) -> list[dict]:
    full_text = path.read_text(encoding="utf-8-sig")
    section = full_text.split("## Source register", 1)[1].split("## Dimension support", 1)[0]
    evidence = []
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 7 or not re.fullmatch(r"`[a-z][a-z0-9_]+`", cells[1]):
            continue
        evidence.append({"evidence_id": cells[1].strip("`"), "source": cells[2],
                         "url": cells[3], "quote": cells[4]})
    human = re.search(r"^- Confirmed human evidence:\s*`([a-z][a-z0-9_]*)`\s*[^\n]*?\s+M Abdullah and M Umar directly confirmed[^\n]+", full_text, re.M)
    if human:
        evidence.append({"evidence_id": human.group(1),
                         "source": "M Abdullah and M Umar, 2026-12-05 team-profile attestation",
                         "url": "", "quote": human.group(0).split("`", 2)[-1].strip(" -—â€”")})
    return evidence


def parse_reviewer(path: Path) -> dict[tuple[str, str], dict]:
    text = path.read_text(encoding="utf-8-sig")
    results = {}
    current = None
    for line in text.splitlines():
        match = re.fullmatch(r"## Case `(scorer_\d\d)`", line)
        if match:
            current = match.group(1)
        cells = [cell.strip() for cell in line.split("|")]
        if current and len(cells) >= 7 and cells[1] in DIMENSIONS:
            raw = cells[2]
            results[current, cells[1]] = {
                "score": None if raw == "Abstain" else int(raw),
                "confidence": None if raw == "Abstain" else float(cells[3]),
                "evidence_ids": re.findall(r"`([^`]+)`", cells[4]),
                "reason": cells[5],
            }
    if len(results) != 36:
        raise ValueError(f"{path}: expected 36 dimension decisions, got {len(results)}")
    return results


def parse_consensus(path: Path) -> dict[tuple[str, str], dict]:
    results = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 8 or not re.fullmatch(r"`scorer_\d\d`", cells[1]):
            continue
        match = re.match(r"\*\*([0-5])\*\*:\s*(.+)", cells[5])
        if not match:
            raise ValueError(f"Missing numeric consensus: {line}")
        key = (cells[1].strip("`"), cells[2])
        if key in results:
            raise ValueError(f"Duplicate consensus: {key}")
        results[key] = {"score": int(match.group(1)), "reason": match.group(2),
                        "evidence_ids": re.findall(r"`([^`]+)`", cells[6])}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", action="store_true", help="Import the fresh Track A review ZIP")
    args = parser.parse_args()
    submission = ROOT / "outputs/human-review-next" / (
        "submitted-track-A-v3" if args.fresh else "submitted-track-A-v2")
    input_dir = submission / "extracted/track-A"
    output = ROOT / "jobs/finetune/datasets" / (
        "reviewed-track-A-fresh-consensus.jsonl" if args.fresh else "reviewed-track-A-consensus.jsonl")
    combined_path = ROOT / "jobs/finetune/datasets" / (
        "reviewed-scoreonly-v4-fresh-train.jsonl" if args.fresh else "reviewed-scoreonly-v3-train.jsonl")
    manifest_path = ROOT / "outputs/human-review-next" / (
        "track-A-fresh-import-manifest.json" if args.fresh else "track-A-import-manifest.json")
    first = parse_reviewer(input_dir / "m-abdullah-scores.md")
    second = parse_reviewer(input_dir / "m-umar-scores.md")
    consensus = parse_consensus(input_dir / "consensus.md")
    differences = {key for key in first if first[key]["score"] != second[key]["score"]}
    if differences != set(consensus):
        raise ValueError("Consensus rows do not match reviewer score disagreements")
    rows, abstentions = [], []
    for number in range(1, 7):
        case = f"scorer_{number:02d}"
        proposal = fields(input_dir / "sources" / f"{case}.md")
        evidence = parse_sources(input_dir / "sources" / f"{case}.md")
        supplied = {item["evidence_id"] for item in evidence}
        idea = {"id": case, "name": proposal["Proposed name"],
                "customer": proposal["Target user"],
                "problem": proposal["Problem and current workaround"],
                "summary": proposal["MVP"]}
        for dimension in DIMENSIONS:
            key = case, dimension
            a, b = first[key], second[key]
            if a["score"] is None or b["score"] is None:
                if a["score"] != b["score"]:
                    raise ValueError(f"Unresolved score/abstain disagreement: {key}")
                abstentions.append({"case_id": case, "dimension": dimension,
                                    "abdullah_reason": a["reason"], "umar_reason": b["reason"]})
                continue
            choice = consensus[key] if key in consensus else a
            citations = choice["evidence_ids"]
            if not citations or not set(citations) <= supplied:
                raise ValueError(f"Unknown/missing evidence for {key}: {citations}")
            hours = re.search(r"(\d+) hours per week each", proposal["Team profile"])
            record = {
                "example_id": example_id(case, dimension), "idea_id": case,
                "idea": idea, "dimension": dimension, "score": choice["score"],
                "confidence": min(a["confidence"], b["confidence"]),
                "evidence": [item for item in evidence if item["evidence_id"] in citations],
                "evidence_ids": citations, "reason": choice["reason"],
                "rubric_version": f"{dimension}@v1", "human_checked": True,
                "reviewed_by": "M Abdullah and M Umar (user-confirmed consensus)",
                "reviewed_at": "2026-12-05", "split": "train",
                "profile": {"team_size": 2, "hours_per_week_per_member": int(hours.group(1)) if hours else 10,
                            "weeks_available": 12, "status": "provisional source-form assumption"},
                "features": {}, "label_provenance": (
                    "fresh human review, prior AI-score exposure disclosed" if args.fresh
                    else "user-confirmed Track A consensus; source files include AI-assisted draft history"),
            }
            if args.fresh:
                record["profile"]["status"] = "confirmed in source form"
                record["profile"]["roles"] = "M Abdullah: web development; M Umar: AI-stack engineering"
            record["messages"] = training_messages(record)
            rows.append(record)
    existing = [record for record in read_jsonl(ROOT / "jobs/finetune/datasets/split/train.jsonl")
                if record.get("human_checked") is True]
    combined = existing + rows
    heldout = read_jsonl(ROOT / "jobs/finetune/datasets/split/test.jsonl")
    heldout_ids = {record["idea_id"] for record in heldout}
    if {record["idea_id"] for record in rows} & heldout_ids:
        raise ValueError("Track A ideas overlap held-out test ideas")
    expected = 84 if args.fresh else 78
    report = validate_records(combined, minimum_examples=expected, minimum_reviewed=expected)
    if not report.ready:
        raise ValueError(report.errors)
    train, validation = reviewed_split(combined)
    write_jsonl(output, rows)
    write_jsonl(combined_path, combined)
    manifest = {
        "input_zip_sha256": hashlib.sha256((submission / "submitted.zip").read_bytes()).hexdigest(),
        "user_confirmation": "2026-12-05: user explicitly instructed use of completed fresh Track A reviews" if args.fresh else "2026-12-05: user explicitly instructed acceptance of corrected Track A reviews",
        "scored_rows": len(rows), "abstentions": abstentions,
        "consensus_disagreements_resolved": len(consensus),
        "consensus_score_counts": dict(sorted(Counter(int(r["score"]) for r in rows).items())),
        "combined_rows": len(combined), "reviewed_train_rows": len(train),
        "reviewed_validation_rows": len(validation),
        "test_idea_overlap": False,
        "profile_caution": "Confirmed team profile in all six source forms; prior AI-score exposure disclosed." if args.fresh else "All six source forms still mark team profile as assumed; learning dimension abstained.",
        "training_status": "data prepared; model run requires CUDA environment",
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "abstentions"}, indent=2))


if __name__ == "__main__":
    main()
