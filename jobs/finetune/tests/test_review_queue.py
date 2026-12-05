import pytest

from jobs.finetune.dataset import DIMENSIONS, mark_reviewed
from jobs.finetune.merge_reviews import merge_reviews
from jobs.finetune.prepare_review_queue import select_review_queue


def records() -> list[dict]:
    result = []
    for dimension in DIMENSIONS:
        for index in range(12):
            evidence_id = f"idea-{index}#c0"
            result.append(
                {
                    "example_id": f"{dimension}-{index}", "idea_id": f"idea-{index}",
                    "dimension": dimension, "rubric_version": f"{dimension}@v1",
                    "score": 2 + index % 3, "confidence": 0.7,
                    "evidence": [{"evidence_id": evidence_id}],
                    "evidence_ids": [evidence_id], "reason": "draft",
                    "human_checked": False, "reviewed_by": None, "reviewed_at": None,
                }
            )
    return result


def test_queue_selects_equal_dimension_counts_without_signing() -> None:
    queue = select_review_queue(records(), per_dimension=10)
    assert len(queue) == 60
    assert all(sum(item["dimension"] == dimension for item in queue) == 10 for dimension in DIMENSIONS)
    assert not any(item["human_checked"] for item in queue)


def test_merge_accepts_only_signed_reviews_and_preserves_order() -> None:
    master = records()
    review = mark_reviewed(master[0], reviewer="Human", score=1, reason="Corrected")
    result, count = merge_reviews(master, [review, master[1]])
    assert count == 1
    assert result[0]["score"] == 1
    assert result[0]["human_checked"] is True
    assert result[1]["human_checked"] is False


def test_merge_rejects_evidence_tampering() -> None:
    master = records()
    review = mark_reviewed(master[0], reviewer="Human")
    review["evidence"] = []
    with pytest.raises(ValueError, match="changed supplied evidence"):
        merge_reviews(master, [review])
