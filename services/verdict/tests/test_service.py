from app.main import VerdictServiceRequest, compute
from services.api.app.models import (
    Dimension,
    DimensionScore,
    GateInput,
    StudentProfile,
    ValidateRequest,
)


def service_request() -> VerdictServiceRequest:
    return VerdictServiceRequest(
        idea_id="idea_fixed",
        run_id="run_fixed",
        version=1,
        validation=ValidateRequest(
            title="Study group matcher",
            description="Matches students using schedule and course constraints.",
            profile=StudentProfile(
                hours_per_week=10,
                weeks_available=12,
                team_size=2,
                goal="course_project",
            ),
            gates=GateInput(
                independent_sources=4,
                platforms=3,
                estimated_build_hours=120,
            ),
            scores=[
                DimensionScore(
                    dimension=dimension,
                    score=4,
                    confidence=0.8,
                    evidence_ids=[f"card_{dimension.value}#c0"],
                )
                for dimension in Dimension
            ],
        ),
    )


def test_same_input_produces_same_decision_payload() -> None:
    first = compute(service_request())
    second = compute(service_request())
    assert first == second
    assert first.idea_id == "idea_fixed"
    assert first.run_id == "run_fixed"
