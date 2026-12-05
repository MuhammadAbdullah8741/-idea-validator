from jobs.finetune.evaluate_hosted_gemini import evaluate_record


def test_gemini_response_extracts_score_citation_and_usage() -> None:
    record = {"example_id": "one", "score": 4,
              "evidence": [{"evidence_id": "card-1"}]}
    response = {
        "responseId": "response-1",
        "candidates": [{"content": {"parts": [
            {"text": '{"score":3,"evidence_ids":["card-1"]}'}
        ]}}],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100},
    }
    row = evaluate_record(record, response, 120.0)
    assert row["score"] == 3
    assert row["json_valid"] and row["citations_valid"]
    assert row["free_tier_cost_usd"] == 0
    assert row["paid_standard_estimate_usd"] == 0.00055
