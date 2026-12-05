from fastapi.testclient import TestClient

from app.main import app, runtime
from app.models import ScoreRequest
from app.runtime import extract_json


def payload() -> dict:
    return {
        "dimension": "demand_pain", "idea": {"name": "Test"}, "profile": {},
        "evidence": [{"evidence_id": "card#c0", "quote": "pain", "source": "hn", "url": "https://example.com"}],
        "features": {}, "rubric_version": "demand_pain@v1",
    }


def test_extract_json_ignores_wrapper_text() -> None:
    assert extract_json('answer: {"score": 4}') == {"score": 4}


def test_unconfigured_service_returns_503(monkeypatch) -> None:
    monkeypatch.setattr(runtime, "model_path", None)
    response = TestClient(app).post("/score", json=payload())
    assert response.status_code == 503


def test_runtime_validates_generated_citations(monkeypatch) -> None:
    monkeypatch.setattr(runtime, "model_path", "adapter")
    monkeypatch.setattr(
        runtime,
        "generate",
        lambda _request: '{"score":4,"confidence":0.8,"evidence_ids":["card#c0"],"reason":"Evidence shows pain.","abstained":false}',
    )
    result = runtime.score(ScoreRequest.model_validate(payload()))
    assert result.score == 4
    assert result.evidence_ids == ["card#c0"]
