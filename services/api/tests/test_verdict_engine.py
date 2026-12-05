from __future__ import annotations

import os
import subprocess
import sys

import pytest

from app.models import (
    Dimension,
    DimensionScore,
    GateInput,
    Goal,
    StudentProfile,
    ValidateRequest,
    Verdict,
)
from app.verdict_engine import evaluate


def test_threshold_environment_is_loaded_in_new_process() -> None:
    env = {**os.environ, "T_GO": "80", "T_NO": "50"}
    result = subprocess.run(
        [sys.executable, "-c", "from app.verdict_engine import T_GO; print(T_GO)"],
        env=env, capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip() == "80.0"


def scores(**overrides: float) -> list[DimensionScore]:
    values = {
        "demand_pain": 4,
        "competition": 3,
        "differentiation": 4,
        "feasibility": 4,
        "risk": 4,
        "learning": 5,
    }
    values.update(overrides)
    return [
        DimensionScore(
            dimension=Dimension(name),
            score=value,
            confidence=0.8,
            evidence_ids=[f"card_{name}#c0"],
        )
        for name, value in values.items()
    ]


def request(
    *,
    score_overrides: dict[str, float] | None = None,
    sources: int = 5,
    platforms: int = 3,
    estimated_hours: float = 100,
    hours_per_week: float = 10,
    weeks: int = 12,
    team: int = 2,
    blocker: str | None = None,
    duplicate: str | None = None,
) -> ValidateRequest:
    return ValidateRequest(
        title="Evidence-backed course idea",
        description="A sufficiently descriptive project idea for deterministic testing.",
        profile=StudentProfile(
            hours_per_week=hours_per_week,
            weeks_available=weeks,
            team_size=team,
            goal=Goal.COURSE_PROJECT,
        ),
        gates=GateInput(
            independent_sources=sources,
            platforms=platforms,
            estimated_build_hours=estimated_hours,
            legal_or_safety_blocker=blocker,
            duplicate_product=duplicate,
        ),
        scores=scores(**(score_overrides or {})),
    )


def test_strong_course_project_is_go() -> None:
    result = evaluate(request())
    assert result.verdict == Verdict.GO
    assert result.score >= 70
    assert result.gates.evidence == "pass"


@pytest.mark.parametrize("sources,platforms", [(2, 2), (3, 1)])
def test_evidence_gate_abstains(sources: int, platforms: int) -> None:
    result = evaluate(request(sources=sources, platforms=platforms))
    assert result.verdict == Verdict.INSUFFICIENT_EVIDENCE
    assert result.gates.evidence == "fail"


def test_profile_capacity_controls_feasibility_gate() -> None:
    result = evaluate(request(estimated_hours=300, hours_per_week=5, weeks=10, team=1))
    assert result.verdict == Verdict.NO_GO
    assert result.gates.feasibility == "fail"
    assert "250" in (result.gates.reason or "")


def test_risk_gate_overrides_high_score() -> None:
    result = evaluate(
        request(blocker="Collection of private medical records is required.")
    )
    assert result.verdict == Verdict.NO_GO
    assert result.gates.risk == "fail"


def test_duplicate_gate_allows_real_differentiation() -> None:
    blocked = evaluate(
        request(score_overrides={"differentiation": 2.5}, duplicate="ExistingApp")
    )
    allowed = evaluate(
        request(score_overrides={"differentiation": 3}, duplicate="ExistingApp")
    )
    assert blocked.gates.duplicate == "fail"
    assert allowed.gates.duplicate == "pass"


def test_floor_breach_produces_pivot_even_with_high_total() -> None:
    result = evaluate(request(score_overrides={"competition": 1.0}))
    assert result.verdict == Verdict.PIVOT
    assert result.weakest_dimension == Dimension.COMPETITION
