from jobs.finetune import build_dataset


def test_evidence_query_respects_kb_limit(monkeypatch) -> None:
    captured = {}

    def fake_request(_url, payload):
        captured.update(payload)
        return {"results": []}

    monkeypatch.setattr(build_dataset, "request_json", fake_request)
    build_dataset.evidence_for(
        "http://kb", {"id": "idea-1", "name": "N" * 300, "summary": "S" * 300}, 8
    )
    assert 2 <= len(captured["query"]) <= 500
