from __future__ import annotations

import re

from .models import Evidence, ValidationRequest


PAIN = re.compile(r"\b(need|struggle|pain|slow|manual|difficult|problem|wish)\b", re.I)
RISK = re.compile(r"\b(legal|privacy|medical|unsafe|copyright|personal data)\b", re.I)
PRODUCT = re.compile(r"\b(app|tool|platform|product|service|software)\b", re.I)


def computed_features(
    request: ValidationRequest, evidence: list[Evidence]
) -> dict[str, float | int | bool]:
    joined = " ".join(item.quote for item in evidence)
    complaint_count = sum(1 for item in evidence if PAIN.search(item.quote))
    competitor_count = sum(1 for item in evidence if PRODUCT.search(item.quote))
    risk_signal_count = len(RISK.findall(joined))
    title_tokens = set(re.findall(r"[a-z0-9]+", request.title.lower()))
    skill_tokens = {skill.lower() for skill in request.profile.skills}
    skill_match = len(title_tokens & skill_tokens) / max(1, len(skill_tokens))
    return {
        "source_count": len({item.source for item in evidence}),
        "complaint_count": complaint_count,
        "competitor_count": competitor_count,
        "direct_duplicate_count": 0,
        "gap_count": complaint_count,
        "unique_feature_count": max(1, len(title_tokens) // 2),
        "estimated_hours": request.estimated_hours,
        "available_hours": request.profile.available_hours,
        "skill_match": skill_match,
        "compute_fit": request.profile.compute != "laptop"
        or request.estimated_hours < 200,
        "risk_signal_count": risk_signal_count,
        "legal_blocker": "legal blocker" in joined.lower(),
        "privacy_blocker": "privacy blocker" in joined.lower(),
        "platform_dependency": "platform dependency" in joined.lower(),
        "new_skill_count": max(1, 3 - len(request.profile.skills)),
        "target_skill_match": len(request.profile.interests),
        "portfolio_components": 3,
    }
