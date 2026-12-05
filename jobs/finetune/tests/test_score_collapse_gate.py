from jobs.finetune import evaluate_models
from jobs.finetune.evaluate_local_models import summarize


def test_constant_scores_are_flagged_despite_valid_format_and_citations(monkeypatch):
    records = [
        {"score": 1.0, "evidence": [{"evidence_id": "e1"}]},
        {"score": 4.0, "evidence": [{"evidence_id": "e1"}]},
    ]
    monkeypatch.setattr(
        evaluate_models, "post", lambda *_: ({"score": 1.0, "evidence_ids": ["e1"]}, 1.0)
    )
    endpoint = evaluate_models.evaluate("adapter", "http://test", records)
    assert endpoint["json_validity"] == 1
    assert endpoint["valid_evidence_share"] == 1
    assert endpoint["score_collapse_detected"] is True
    assert endpoint["distinct_predicted_scores"] == 1

    local = summarize("adapter", [
        {"score": 1.0, "gold_score": record["score"], "json_valid": True,
         "citations_valid": True, "latency_ms": 1.0}
        for record in records
    ])
    assert local["score_collapse_detected"] is True


def test_empty_citations_do_not_count_as_valid(monkeypatch):
    monkeypatch.setattr(
        evaluate_models, "post", lambda *_: ({"score": 2.0, "evidence_ids": []}, 1.0)
    )
    result = evaluate_models.evaluate(
        "adapter", "http://test", [{"score": 2.0, "evidence": [{"evidence_id": "e1"}]}]
    )
    assert result["valid_evidence_share"] == 0
