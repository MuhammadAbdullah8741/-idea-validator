from __future__ import annotations

import math
import os
from dataclasses import dataclass
from uuid import uuid4

from .models import (
    Dimension,
    DimensionScore,
    GateResult,
    Goal,
    SensitivityResult,
    Stability,
    ValidateRequest,
    Verdict,
    VerdictResult,
    WhatWouldMakeGo,
)


WEIGHTS: dict[Goal, dict[Dimension, float]] = {
    Goal.STARTUP: {
        Dimension.DEMAND_PAIN: 25,
        Dimension.COMPETITION: 20,
        Dimension.DIFFERENTIATION: 20,
        Dimension.FEASIBILITY: 15,
        Dimension.RISK: 15,
        Dimension.LEARNING: 5,
    },
    Goal.PORTFOLIO: {
        Dimension.DEMAND_PAIN: 15,
        Dimension.COMPETITION: 15,
        Dimension.DIFFERENTIATION: 15,
        Dimension.FEASIBILITY: 25,
        Dimension.RISK: 10,
        Dimension.LEARNING: 20,
    },
    Goal.COURSE_PROJECT: {
        Dimension.DEMAND_PAIN: 10,
        Dimension.COMPETITION: 10,
        Dimension.DIFFERENTIATION: 15,
        Dimension.FEASIBILITY: 35,
        Dimension.RISK: 10,
        Dimension.LEARNING: 20,
    },
}

def _setting(name: str, default: float) -> float:
    value = float(os.getenv(name, str(default)))
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


T_GO = _setting("T_GO", 70.0)
T_NO = _setting("T_NO", 50.0)
FLOOR = _setting("FLOOR", 1.5)
MINIMUM_CONFIDENCE = _setting("MINIMUM_CONFIDENCE", 0.5)
if not (0 <= T_NO < T_GO <= 100 and 0 <= FLOOR <= 5
        and 0 <= MINIMUM_CONFIDENCE <= 1):
    raise ValueError("invalid verdict thresholds or floor")
FLOOR_DIMENSIONS = set(Dimension) - {Dimension.LEARNING}


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    weakest: Dimension | None


def weighted_score(
    scores: dict[Dimension, float], weights: dict[Dimension, float]
) -> float:
    total_weight = sum(weights.values())
    if abs(total_weight - 100.0) > 0.01:
        raise ValueError("weights must add to 100")
    return round(sum(weights[d] * scores[d] for d in Dimension) / 5.0, 2)


def overall_confidence(scores: list[DimensionScore], independent_sources: int) -> float:
    mean_confidence = sum(item.confidence for item in scores) / len(scores)
    source_factor = min(1.0, independent_sources / 5.0)
    return round(0.7 * mean_confidence + 0.3 * source_factor, 3)


def decide(score: float, scores: dict[Dimension, float]) -> Decision:
    weakest = min(scores, key=scores.get)
    has_floor_breach = any(scores[d] < FLOOR for d in FLOOR_DIMENSIONS)
    if score >= T_GO and not has_floor_breach:
        return Decision(Verdict.GO, weakest)
    if score >= T_NO:
        return Decision(Verdict.PIVOT, weakest)
    return Decision(Verdict.NO_GO, weakest)


def _redistribute_weight(
    original: dict[Dimension, float], selected: Dimension, multiplier: float
) -> dict[Dimension, float]:
    changed = original[selected] * multiplier
    difference = changed - original[selected]
    others_total = 100.0 - original[selected]
    adjusted = dict(original)
    adjusted[selected] = changed
    for dimension in Dimension:
        if dimension != selected:
            adjusted[dimension] -= difference * (original[dimension] / others_total)
    return adjusted


def sensitivity_check(
    base_verdict: Verdict,
    score_values: dict[Dimension, float],
    score_models: list[DimensionScore],
    weights: dict[Dimension, float],
) -> SensitivityResult:
    flipped = 0
    examples: list[str] = []
    runs = 0

    for selected in Dimension:
        for multiplier in (0.8, 1.2):
            candidate_weights = _redistribute_weight(weights, selected, multiplier)
            candidate_score = weighted_score(score_values, candidate_weights)
            candidate = decide(candidate_score, score_values).verdict
            runs += 1
            if candidate != base_verdict:
                flipped += 1
                examples.append(
                    f"{selected.value} weight {multiplier:.1f}x changes verdict to {candidate.value}"
                )

    least_confident = min(score_models, key=lambda item: item.confidence).dimension
    for delta in (-1.0, 1.0):
        candidate_scores = dict(score_values)
        candidate_scores[least_confident] = min(
            5.0, max(0.0, candidate_scores[least_confident] + delta)
        )
        candidate_score = weighted_score(candidate_scores, weights)
        candidate = decide(candidate_score, candidate_scores).verdict
        runs += 1
        if candidate != base_verdict:
            flipped += 1
            examples.append(
                f"{least_confident.value} score {delta:+.0f} changes verdict to {candidate.value}"
            )

    return SensitivityResult(runs=runs, flipped=flipped, examples=examples[:5])


def find_smallest_go_change(
    score_values: dict[Dimension, float], weights: dict[Dimension, float]
) -> list[WhatWouldMakeGo]:
    candidates: list[tuple[float, WhatWouldMakeGo]] = []
    for dimension in Dimension:
        original = score_values[dimension]
        candidate = original + 0.5
        while candidate <= 5.0:
            modified = dict(score_values)
            modified[dimension] = candidate
            new_score = weighted_score(modified, weights)
            new_verdict = decide(new_score, modified).verdict
            if new_verdict == Verdict.GO:
                candidates.append(
                    (
                        candidate - original,
                        WhatWouldMakeGo(
                            change=f"Raise {dimension.value} from {original:g} to {candidate:g}",
                            new_score=new_score,
                            new_verdict=new_verdict,
                        ),
                    )
                )
                break
            candidate += 0.5
    candidates.sort(key=lambda item: (item[0], -item[1].new_score))
    return [item[1] for item in candidates[:3]]


def evaluate(request: ValidateRequest, *, run_id: str | None = None) -> VerdictResult:
    run_id = run_id or f"run_{uuid4().hex[:10]}"
    idea_id = f"idea_{uuid4().hex[:10]}"
    values = {item.dimension: item.score for item in request.scores}
    differentiation = values[Dimension.DIFFERENTIATION]
    weights = WEIGHTS[request.profile.goal]
    confidence = overall_confidence(request.scores, request.gates.independent_sources)
    score = weighted_score(values, weights)

    gates = GateResult(
        evidence="pass",
        feasibility="pass",
        risk="pass",
        duplicate="pass",
    )
    forced_verdict: Verdict | None = None

    if request.gates.independent_sources < 3 or request.gates.platforms < 2:
        gates.evidence = "fail"
        gates.reason = "At least 3 independent sources on 2 platforms are required."
        forced_verdict = Verdict.INSUFFICIENT_EVIDENCE
    elif request.gates.estimated_build_hours > request.profile.total_hours:
        gates.feasibility = "fail"
        gap = request.gates.estimated_build_hours - request.profile.total_hours
        gates.reason = (
            f"Estimated build effort exceeds available capacity by {gap:g} hours."
        )
        forced_verdict = Verdict.NO_GO
    elif request.gates.legal_or_safety_blocker:
        gates.risk = "fail"
        gates.reason = request.gates.legal_or_safety_blocker
        forced_verdict = Verdict.NO_GO
    elif request.gates.duplicate_product and differentiation < 3:
        gates.duplicate = "fail"
        gates.reason = f"Core duplicate found: {request.gates.duplicate_product}."
        forced_verdict = Verdict.NO_GO
    elif confidence < MINIMUM_CONFIDENCE:
        gates.reason = "Overall confidence is below 0.5."
        forced_verdict = Verdict.INSUFFICIENT_EVIDENCE

    base_decision = decide(score, values)
    verdict = forced_verdict or base_decision.verdict
    sensitivity = (
        sensitivity_check(verdict, values, request.scores, weights)
        if forced_verdict is None
        else SensitivityResult(runs=0, flipped=0)
    )
    stability = Stability.BORDERLINE if sensitivity.flipped else Stability.STABLE
    changes = (
        find_smallest_go_change(values, weights)
        if forced_verdict is None and verdict != Verdict.GO
        else []
    )

    return VerdictResult(
        idea_id=idea_id,
        run_id=run_id,
        verdict=verdict,
        stability=stability,
        score=score,
        confidence=confidence,
        gates=gates,
        weights=weights,
        thresholds={"T_go": T_GO, "T_no": T_NO, "floor": FLOOR},
        scores=request.scores,
        weakest_dimension=base_decision.weakest,
        what_would_make_go=changes,
        sensitivity=sensitivity,
    )
