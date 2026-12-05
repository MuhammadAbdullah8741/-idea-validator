from fastapi.testclient import TestClient

import app.main as main
from app.main import app


client = TestClient(app)


def test_health_and_ready() -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["status"] == "ready"


def test_register_profile_round_trip() -> None:
    response = client.post(
        "/auth/register",
        json={"email": "member@example.com", "password": "strong-pass-123"},
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    profile = client.get("/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["team_size"] == 2


def test_validation_persists_run_history_compare_and_challenge(monkeypatch) -> None:
    dimensions = {
        "demand_pain": 4,
        "competition": 3,
        "differentiation": 4,
        "feasibility": 4,
        "risk": 4,
        "learning": 5,
    }
    response = client.post(
        "/validate",
        json={
            "title": "Persistent project idea",
            "description": "An idea used to verify SQL-backed run history.",
            "profile": {
                "user_id": "demo-user",
                "skills": ["python"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "course_project",
                "interests": [],
            },
            "gates": {
                "independent_sources": 5,
                "platforms": 3,
                "estimated_build_hours": 180,
            },
            "scores": [
                {
                    "dimension": name,
                    "score": score,
                    "confidence": 0.8,
                    "evidence_ids": [f"card_{name}#c0"],
                }
                for name, score in dimensions.items()
            ],
        },
    )
    assert response.status_code == 202
    run_id = response.json()["run_id"]
    idea_id = response.json()["result"]["idea_id"]
    assert client.get(f"/runs/{run_id}").status_code == 200
    versions = client.get(f"/ideas/{idea_id}/versions")
    assert versions.status_code == 200
    assert versions.json()[0]["verdict"] == "GO"
    compared = client.get(
        "/ideas/compare", params=[("idea_id", idea_id), ("idea_id", idea_id)]
    )
    assert compared.status_code == 200
    assert len(compared.json()) == 2

    async def fake_validators(payload):
        assert payload["estimated_hours"] == 60
        validated = main.store.get_request(idea_id).model_dump(mode="json")
        validated["gates"]["estimated_build_hours"] = payload["estimated_hours"]
        decision = main.evaluate(main.ValidateRequest.model_validate(validated), run_id=payload["run_id"])
        return {"verdict": {**decision.model_dump(mode="json"), "idea_id": payload["idea_id"]},
                "run_id": payload["run_id"], "validation_input": validated, "trace": []}

    monkeypatch.setattr(main, "validators_request", fake_validators)
    agent = client.post("/validate/agents", json={
        "idea_id": "agent-trial", "run_id": "agent-run", "estimated_hours": 60,
    })
    assert agent.status_code == 202
    revised = client.post("/ideas/agent-trial/whatif/effort", json={"estimated_hours": 60})
    assert revised.status_code == 200
    assert revised.json()["version"] == 2
    compared = client.get("/ideas/compare", params=[("idea_id", idea_id), ("idea_id", "agent-trial")])
    assert [item["version"] for item in compared.json()] == [1, 2]

    async def fake_critic(_payload):
        return {
            "critic_version": "critic@v1",
            "results": [
                {
                    "accepted": True, "reason": "Evidence IDs verified.",
                    "evidence_ids": ["card_demand_pain#c0"],
                }
            ],
        }

    monkeypatch.setattr(main, "critic_request", fake_critic)
    challenge = client.post(
        f"/ideas/{idea_id}/challenge",
        json={
            "claim": "Demand evidence supports this score.",
            "evidence_ids": ["card_demand_pain#c0"],
        },
    )
    assert challenge.status_code == 200
    assert challenge.json()["accepted"] is True
