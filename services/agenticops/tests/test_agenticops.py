from fastapi.testclient import TestClient
from cryptography.fernet import Fernet

from app.main import app
from app.store import store


def trace(step: int, *, error: str | None = None) -> dict:
    return {
        "run_id": "run_test", "step_id": step, "agent": "orchestrator",
        "kind": "error" if error else "decision", "output_summary": "done",
        "cost_usd": 0.01, "latency_ms": 25, "retries": 0,
        "cache_hit": step == 2, "error": error,
        "ts": f"2026-01-01T00:00:0{step}Z", "service": "orchestrator",
    }


def client() -> TestClient:
    store.create_schema()
    store.clear()
    return TestClient(app)


def test_trace_ingestion_is_idempotent_and_summarized() -> None:
    api = client()
    payload = {"records": [trace(1), trace(2)]}
    assert api.post("/traces/batch", json=payload).json()["inserted"] == 2
    assert api.post("/traces/batch", json=payload).json()["duplicates"] == 2
    summary = api.get("/runs/run_test").json()
    assert summary["steps"] == 2
    assert summary["cost_usd"] == 0.02
    assert summary["cache_hits"] == 1


def test_metrics_and_alerts_report_errors(monkeypatch) -> None:
    api = client()
    api.post("/traces/batch", json={"records": [trace(1, error="Timeout")]})
    metrics = api.get("/metrics")
    assert "idea_validator_agenticops_errors_total 1" in metrics.text
    monkeypatch.setenv("ALERT_ERROR_RATE", "0.1")
    assert api.get("/alerts").json()[0]["code"] == "high_error_rate"
    assert api.get("/metrics.json").json()["runs_total"] == 1
    assert "Idea Validator AgenticOps" in api.get("/dashboard").text


def test_scorer_fallback_metric_counts_unique_trace() -> None:
    api = client()
    fallback = {**trace(1), "tool": "score_fallback", "service": "validators"}
    payload = {"records": [fallback]}
    assert api.post("/traces/batch", json=payload).json()["inserted"] == 1
    assert api.post("/traces/batch", json=payload).json()["duplicates"] == 1
    assert api.get("/metrics.json").json()["scorer_fallbacks_total"] == 1
    assert "idea_validator_agenticops_scorer_fallbacks_total 1" in api.get("/metrics").text
    assert "Scorer fallbacks" in api.get("/dashboard").text


def test_prompt_versions_are_immutable_and_activatable() -> None:
    api = client()
    prompt = {"name": "idea-skeptic", "version": "v1", "template": "Review {idea}", "variables": ["idea"]}
    assert api.post("/prompts", json=prompt).status_code == 201
    assert api.post("/prompts", json=prompt).status_code == 409
    activated = api.post("/prompts/idea-skeptic/v1/activate").json()
    assert activated["active"] is True
    assert api.get("/prompts/idea-skeptic").json()["content_hash"] == activated["content_hash"]


def test_evaluation_ids_are_immutable() -> None:
    api = client()
    evaluation = {
        "evaluation_id": "eval_1", "model": "scorer@v1",
        "dataset_version": "reviewed@v1", "metrics": {"mae": 0.4}, "passed": True,
    }
    assert api.post("/evaluations", json=evaluation).status_code == 201
    assert api.post("/evaluations", json=evaluation).status_code == 409
    assert api.get("/evaluations").json()[0]["metrics"]["mae"] == 0.4


def test_artifacts_require_auth_and_are_encrypted_at_rest(monkeypatch) -> None:
    api = client()
    monkeypatch.setenv("AGENTICOPS_TOKEN", "test-token")
    monkeypatch.setenv("ARTIFACT_ENCRYPTION_KEY", Fernet.generate_key().decode())
    artifact = {
        "artifact_id": "artifact_run_test", "run_id": "run_test",
        "workflow": "discover", "workflow_version": "orchestrator-discover@v1",
        "input_payload": {"profile": {"skills": ["python"]}},
        "output_payload": {"status": "completed"},
        "config_versions": {"verdict": "m11@v1"},
    }
    assert api.post("/artifacts", json=artifact).status_code == 401
    headers = {"X-AgenticOps-Token": "test-token"}
    created = api.post("/artifacts", json=artifact, headers=headers)
    assert created.status_code == 201
    restored = api.get("/artifacts/artifact_run_test", headers=headers).json()
    assert restored["input_payload"] == artifact["input_payload"]
    assert "input_payload" not in created.json()
    assert api.post("/artifacts", json=artifact, headers=headers).status_code == 409


def test_artifacts_fail_closed_without_security_configuration(monkeypatch) -> None:
    api = client()
    monkeypatch.delenv("AGENTICOPS_TOKEN", raising=False)
    response = api.get("/artifacts/missing")
    assert response.status_code == 503
