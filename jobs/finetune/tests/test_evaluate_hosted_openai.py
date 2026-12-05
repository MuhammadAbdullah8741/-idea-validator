from jobs.finetune.evaluate_hosted_openai import cost_usd, evaluate_record, response_text


def test_hosted_response_checks_citations_and_usage() -> None:
    record = {
        "example_id": "example-1", "score": 4,
        "evidence": [{"evidence_id": "card-1"}],
    }
    response = {
        "id": "resp-1",
        "output": [{"content": [{"type": "output_text", "text":
                    '{"score":3,"evidence_ids":["card-1"]}'}]}],
        "usage": {"input_tokens": 1000, "output_tokens": 100,
                  "input_tokens_details": {"cached_tokens": 200}},
    }
    row = evaluate_record(record, response, 123.0)
    assert response_text(response).startswith('{"score":3')
    assert row["score"] == 3
    assert row["citations_valid"]
    assert row["estimated_cost_usd"] == 0.000132
    assert cost_usd(response["usage"]) == row["estimated_cost_usd"]


def test_hosted_response_rejects_unknown_citation() -> None:
    record = {"example_id": "example-1", "score": 4,
              "evidence": [{"evidence_id": "card-1"}]}
    response = {"output": [{"content": [{"type": "output_text", "text":
                '{"score":3,"evidence_ids":["other"]}'}]}]}
    row = evaluate_record(record, response, 123.0)
    assert row["json_valid"]
    assert not row["citations_valid"]
