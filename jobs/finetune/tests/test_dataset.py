from jobs.finetune.dataset import DIMENSIONS, mark_reviewed, split_by_idea, validate_records


def record(idea_id: str, dimension: str, score: int, index: int) -> dict:
    evidence_id = f"{idea_id}#c0"
    return {
        "example_id": f"e{index}", "idea_id": idea_id, "dimension": dimension,
        "idea": {"id": idea_id}, "profile": {}, "features": {},
        "evidence": [{"evidence_id": evidence_id}], "evidence_ids": [evidence_id],
        "score": score, "confidence": 0.8, "reason": "Reviewed against rubric.",
        "rubric_version": f"{dimension}@v1", "human_checked": False,
        "reviewed_by": None, "reviewed_at": None,
    }


def test_split_never_leaks_an_idea() -> None:
    records = [record(f"idea-{i}", dimension, i % 6, i * 10 + j) for i in range(10) for j, dimension in enumerate(DIMENSIONS)]
    records[0] = mark_reviewed(records[0], reviewer="Reviewer")
    train, test = split_by_idea(records, seed=7)
    assert {item["idea_id"] for item in train}.isdisjoint({item["idea_id"] for item in test})
    assert all(item["messages"] for item in train + test)
    assert any(item["human_checked"] for item in test)


def test_gate_reports_short_unreviewed_dataset() -> None:
    records = [record("idea-1", dimension, index, index) for index, dimension in enumerate(DIMENSIONS)]
    report = validate_records(records)
    assert not report.ready
    assert any("at least 300" in error for error in report.errors)
    assert any("human-reviewed" in error for error in report.errors)


def test_gate_passes_complete_reviewed_fixture() -> None:
    records = []
    for index in range(300):
        item = record(f"idea-{index // 6}", DIMENSIONS[index % 6], index % 6, index)
        if index < 60:
            item = mark_reviewed(item, reviewer="Reviewer")
        records.append(item)
    report = validate_records(records)
    assert report.ready, report.errors
    assert report.reviewed == 60


def test_gate_rejects_tuning_overlap_and_bad_citation() -> None:
    records = [record(f"idea-{i // 6}", DIMENSIONS[i % 6], i % 6, i) for i in range(300)]
    for index in range(60):
        records[index] = mark_reviewed(records[index], reviewer="Reviewer")
    records[0]["evidence_ids"] = ["not-supplied"]
    report = validate_records(records, tuning_idea_ids={"idea-1"})
    assert not report.ready
    assert any("overlaps" in error for error in report.errors)
    assert any("cite supplied" in error for error in report.errors)
