"""Freeze M11 inputs from checked Track B forms before human verdict review.

This uses the deployed scorer's deterministic fallback. Unsupported dimensions
receive zero score and confidence, visibly recording the missing evidence.
Feature estimates below are explicit and intentionally conservative; they are
machine inputs, not human labels or proof of local demand.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from eval.audit_track_b_sources import check_case
from services.scorer.app.models import Dimension, Evidence, ScoreRequest
from services.scorer.app.rules import rule_score
from services.api.app.models import ValidateRequest


DIMENSIONS = {
    "Demand and pain": Dimension.DEMAND_PAIN,
    "Competition": Dimension.COMPETITION,
    "Differentiation": Dimension.DIFFERENTIATION,
    "Feasibility": Dimension.FEASIBILITY,
    "Risk": Dimension.RISK,
    "Learning": Dimension.LEARNING,
}


def field(text: str, key: str) -> str:
    match = re.search(rf"^- {re.escape(key)}: (.+)$", text, re.M)
    if not match:
        raise ValueError(f"Missing field: {key}")
    return match.group(1).strip()


def parse_rows(text: str) -> tuple[dict[str, Evidence], dict[str, tuple[list[str], str]]]:
    source_section = text.split("## Source register", 1)[1].split("## Dimension support", 1)[0]
    sources = {}
    for line in source_section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) >= 7 and re.fullmatch(r"`[a-z][a-z0-9_]+`", cells[1]):
            evidence_id = cells[1].strip("`")
            sources[evidence_id] = Evidence(
                evidence_id=evidence_id, quote=cells[4], source=cells[2], url=cells[3]
            )
    support = {}
    for line in text.split("## Dimension support", 1)[1].splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) >= 5 and cells[1] in DIMENSIONS:
            support[cells[1]] = (re.findall(r"`([^`]+)`", cells[2]), cells[3])
    return sources, support


def prepare(path: Path) -> dict:
    audit, errors = check_case(path)
    if errors:
        raise ValueError("; ".join(errors))
    text = path.read_text(encoding="utf-8-sig")
    sources, support = parse_rows(text)
    estimate = re.search(r"^- Estimated build hours: (\d+)-(\d+) hours", text, re.M)
    if not estimate:
        raise ValueError(f"Missing build-hour range: {path}")
    upper_hours = int(estimate.group(2))
    title = field(text, "Proposed name")
    mvp = field(text, "MVP")
    profile_id = "team_profile_confirmed"
    profile_evidence = Evidence(
        evidence_id=profile_id,
        quote="Both members confirmed roles and 28 hours per week each for 12 weeks.",
        source="two-member human source review", url="review://team-profile",
    )
    scores = []
    for label, dimension in DIMENSIONS.items():
        ids, assessment = support[label]
        evidence = [sources[id_] if id_ in sources else profile_evidence for id_ in ids]
        if not ids:
            scores.append({
                "dimension": dimension.value, "score": 0, "confidence": 0,
                "evidence_ids": [], "reason": f"No supporting evidence: {assessment}",
                "rubric_version": f"{dimension.value}@v1", "model": "scorer-rule-fallback@v1",
                "features": {},
            })
            continue
        features = {
            "available_hours": 672, "estimated_hours": upper_hours,
            "competitor_count": 1 if dimension == Dimension.COMPETITION else 0,
            "direct_duplicate_count": 0, "gap_count": 0, "unique_feature_count": 0,
            "risk_signal_count": 1 if dimension == Dimension.RISK else 0,
            "new_skill_count": 2, "portfolio_components": 2,
        }
        result = rule_score(ScoreRequest(
            dimension=dimension, idea={"title": title, "mvp": mvp},
            profile={"team_size": 2, "hours_per_week": 28},
            evidence=evidence, features=features, rubric_version=f"{dimension.value}@v1",
        ))
        scores.append({
            "dimension": dimension.value, "score": result.score,
            "confidence": result.confidence, "evidence_ids": result.evidence_ids,
            "reason": f"Rule fallback on cited support; form assessment: {assessment}",
            "rubric_version": result.rubric_version, "model": result.model,
            "features": features,
        })
    validation = {
        "title": title, "description": mvp,
        "profile": {
            "user_id": "team-m-abdullah-m-umar", "skills": ["python", "javascript"],
            "hours_per_week": 28, "weeks_available": 12, "team_size": 2,
            "compute": "laptop", "goal": "course_project", "interests": [],
        },
        "gates": {
            "independent_sources": audit["claimed_publisher_platforms"],
            "platforms": audit["claimed_publisher_platforms"],
            "estimated_build_hours": upper_hours,
            "legal_or_safety_blocker": None, "duplicate_product": None,
        },
        "scores": scores,
    }
    ValidateRequest.model_validate(validation)
    return {
        "case_id": path.stem, "source_form_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_documents": audit["source_documents"],
        "publisher_group_count_from_reviewed_form": audit["claimed_publisher_platforms"],
        "validation": validation,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = [prepare(args.source_dir / f"holdout_{number:02d}.md") for number in range(1, 13)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "method": "deployed scorer deterministic fallback; conservative explicit features",
        "human_verdicts_included": False,
        "assumptions": [
            "Source publisher group counts are taken from member-checked forms; local demand and permission remain unknown.",
            "The high end of each build-hour range is used.",
            "No unverified legal blocker or direct duplicate is asserted.",
            "Unsupported dimensions are assigned score and confidence zero, because M11 requires all six dimensions.",
        ],
        "cases": cases,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Locked {len(cases)} unlabelled M11 inputs in {args.output}")


if __name__ == "__main__":
    main()
