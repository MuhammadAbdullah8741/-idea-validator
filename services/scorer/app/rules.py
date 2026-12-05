from __future__ import annotations

from .models import Dimension, ScoreRequest, ScoreResponse


def clamp(value: float) -> float:
    return round(max(0.0, min(5.0, value)), 2)


def _number(features: dict, name: str, default: float = 0) -> float:
    value = features.get(name, default)
    return float(value) if isinstance(value, (int, float)) else default


def rule_score(request: ScoreRequest) -> ScoreResponse:
    evidence_ids = list(dict.fromkeys(item.evidence_id for item in request.evidence))
    if not evidence_ids:
        return ScoreResponse(
            dimension=request.dimension,
            score=None,
            confidence=0,
            evidence_ids=[],
            reason="The scorer abstained because no evidence IDs were supplied.",
            rubric_version=request.rubric_version,
            model="scorer-rule-fallback@v1",
            abstained=True,
            fallback_used=True,
        )

    features = request.features
    source_count = len({item.source for item in request.evidence})
    confidence = min(0.9, 0.35 + len(evidence_ids) * 0.07 + source_count * 0.08)
    dimension = request.dimension
    if dimension == Dimension.DEMAND_PAIN:
        value = (
            1
            + min(2.5, source_count * 0.7)
            + min(1.5, _number(features, "complaint_count") / 5)
        )
    elif dimension == Dimension.COMPETITION:
        value = 4.5 - min(3.5, _number(features, "competitor_count") * 0.45)
        value -= min(2, _number(features, "direct_duplicate_count") * 1.5)
    elif dimension == Dimension.DIFFERENTIATION:
        value = 1.5 + min(2.5, _number(features, "gap_count") * 0.7)
        value += min(1, _number(features, "unique_feature_count") * 0.25)
        value -= min(2, _number(features, "direct_duplicate_count") * 1.5)
    elif dimension == Dimension.FEASIBILITY:
        available = max(1, _number(features, "available_hours", 1))
        ratio = _number(features, "estimated_hours") / available
        value = 5 - max(0, ratio - 0.5) * 4
        value += _number(features, "skill_match", 0.5) - 0.5
    elif dimension == Dimension.RISK:
        value = 5 - _number(features, "risk_signal_count") * 0.8
        if features.get("legal_blocker") or features.get("privacy_blocker"):
            value = min(value, 1)
    else:
        value = 2.5 + min(1.5, _number(features, "new_skill_count") * 0.4)
        value += min(1, _number(features, "portfolio_components") * 0.2)

    return ScoreResponse(
        dimension=dimension,
        score=clamp(value),
        confidence=round(confidence, 3),
        evidence_ids=evidence_ids,
        reason=f"Score calculated under {request.rubric_version} from computed features and cited evidence.",
        rubric_version=request.rubric_version,
        model="scorer-rule-fallback@v1",
        fallback_used=True,
    )
