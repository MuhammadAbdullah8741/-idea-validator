from eval.cases import mark_reviewed, validate_cases


def case() -> dict:
    dimensions = (
        "demand_pain",
        "competition",
        "differentiation",
        "feasibility",
        "risk",
        "learning",
    )
    return {
        "case_id": "case-1",
        "human_verdict": None,
        "human_checked": False,
        "labelled_by": None,
        "labelled_at": None,
        "label_notes": None,
        "validation": {
            "scores": [
                {"dimension": dimension, "score": 3} for dimension in dimensions
            ]
        },
    }


def test_mark_reviewed_adds_auditable_label() -> None:
    reviewed = mark_reviewed(
        [case()],
        "case-1",
        reviewer="Member One",
        verdict="PIVOT",
        notes="Feasible after narrowing scope.",
    )
    assert reviewed[0]["human_checked"] is True
    assert reviewed[0]["human_verdict"] == "PIVOT"
    assert reviewed[0]["labelled_at"]
    validate_cases(reviewed)


def test_unreviewed_case_can_be_validated_without_fake_label() -> None:
    validate_cases([case()])
