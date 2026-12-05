from __future__ import annotations

import re
from uuid import uuid4

from .models import DiscoverProfile, IdeaCandidate, Objection


def _short_gap(value: str, fallback: str) -> str:
    cleaned = " ".join(value.split()).strip(" .")
    return cleaned[:180] if cleaned else fallback


def generate_ideas(
    niche: str,
    gaps: list[str],
    evidence_ids: list[str],
    profile: DiscoverProfile,
    maximum: int,
) -> list[IdeaCandidate]:
    templates = [
        (
            "Workflow Assistant",
            "A focused assistant that reduces the repeated manual work behind {gap}.",
            90,
        ),
        (
            "Matchmaker",
            "A matching service that connects the right users and resources around {gap}.",
            110,
        ),
        (
            "Insight Dashboard",
            "An evidence dashboard that makes patterns and decisions around {gap} visible.",
            125,
        ),
        (
            "Progress Coach",
            "A lightweight coach that turns {gap} into small measurable actions.",
            80,
        ),
        (
            "Integration Hub",
            "A small integration layer that removes tool switching caused by {gap}.",
            140,
        ),
    ]
    ideas: list[IdeaCandidate] = []
    capacity = profile.total_hours
    for index, (suffix, description, base_hours) in enumerate(templates[:maximum]):
        gap = _short_gap(
            gaps[index % len(gaps)] if gaps else "an underserved workflow",
            "an underserved workflow",
        )
        estimated = base_hours * (0.9 if profile.team_size > 1 else 1.0)
        capacity_penalty = max(0.0, estimated - capacity) / max(capacity, 1) * 60
        evidence_bonus = min(15.0, len(evidence_ids) * 3.0)
        interest_bonus = (
            10.0 if niche.lower() in {x.lower() for x in profile.interests} else 0.0
        )
        skill_bonus = 5.0 if profile.skills else 0.0
        fit = max(
            0.0,
            min(
                100.0,
                70 + evidence_bonus + interest_bonus + skill_bonus - capacity_penalty,
            ),
        )
        title_niche = re.sub(r"[^a-zA-Z0-9 ]", "", niche).title() or "Project"
        ideas.append(
            IdeaCandidate(
                idea_id=f"idea_{uuid4().hex[:10]}",
                title=f"{title_niche} {suffix}",
                description=description.format(gap=gap),
                niche=niche,
                gap=gap,
                estimated_hours=round(estimated, 1),
                fit_score=round(fit, 1),
                evidence_ids=evidence_ids,
            )
        )
    return ideas


def skeptic_objections(
    idea: IdeaCandidate,
    round_number: int,
    source_count: int,
    profile: DiscoverProfile,
) -> list[Objection]:
    if round_number == 1 and (len(idea.evidence_ids) < 3 or source_count < 2):
        return [
            Objection(
                claim="The evidence is too narrow to support this idea confidently.",
                category="evidence",
                severity="high",
                basis="evidence",
                evidence_ids=idea.evidence_ids,
            )
        ]
    if round_number == 2 and "Dashboard" in idea.title:
        return [
            Objection(
                claim="Retrieved products may already cover a similar dashboard workflow.",
                category="competition",
                severity="high",
                basis="evidence",
                evidence_ids=idea.evidence_ids[:2],
            )
        ]
    if round_number == 3 and idea.estimated_hours > profile.total_hours:
        return [
            Objection(
                claim=(
                    f"Estimated effort {idea.estimated_hours:g} hours exceeds the "
                    f"profile capacity of {profile.total_hours:g} hours."
                ),
                category="feasibility",
                severity="high",
                basis="profile",
            )
        ]
    return [
        Objection(
            claim="The idea should narrow its first user segment before validation.",
            category="competition",
            severity="medium",
            basis="evidence",
            evidence_ids=idea.evidence_ids[:1],
        )
    ]


def critic_check(
    objection: Objection,
    valid_evidence_ids: set[str],
) -> Objection:
    if objection.basis == "profile":
        return objection.model_copy(
            update={
                "accepted": True,
                "critic_reason": "The objection is directly supported by the submitted profile.",
            }
        )
    supplied = set(objection.evidence_ids)
    accepted = bool(supplied) and supplied.issubset(valid_evidence_ids)
    return objection.model_copy(
        update={
            "accepted": accepted,
            "critic_reason": (
                "Every cited evidence ID exists in the retrieved set."
                if accepted
                else "The objection has no valid supporting evidence and was discarded."
            ),
        }
    )
