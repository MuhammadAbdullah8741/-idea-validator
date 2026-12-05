import asyncio

import httpx
import pytest

from app import main
from app.models import BudgetUsage, DiscoverRun, TraceEvent, WorkflowState


@pytest.mark.anyio
async def test_discover_start_exposes_progress_before_completion(monkeypatch) -> None:
    main.runs.clear()
    main.requests.clear()
    finish = asyncio.Event()

    async def fake_run(request, *, run_id, on_progress):
        event = TraceEvent(
            run_id=run_id, step_id=1, agent="niche-analyst",
            kind="tool_call", output_summary="Fetched niches", cost_usd=0.001,
        )
        on_progress(event, BudgetUsage(steps=1, cost_usd=0.001))
        await finish.wait()
        return DiscoverRun(
            run_id=run_id, status="completed", state=WorkflowState.COMPLETED,
            budget=request.budget, usage=BudgetUsage(steps=1, cost_usd=0.001),
            trace=[event],
        )

    async def no_publish(*args, **kwargs):
        return None

    monkeypatch.setattr(main.workflow, "run", fake_run)
    monkeypatch.setattr(main, "publish_trace", no_publish)
    monkeypatch.setattr(main, "publish_artifact", no_publish)
    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        started = await client.post("/discover/start", json={
            "profile": {"hours_per_week": 10, "weeks_available": 12,
                        "team_size": 2, "goal": "course_project"}
        })
        assert started.status_code == 202
        run_id = started.json()["run_id"]
        assert started.json()["status"] == "running"
        await asyncio.sleep(0)
        progress = (await client.get(f"/runs/{run_id}")).json()
        assert progress["status"] == "running"
        assert progress["state"] == "niche_selection"
        assert progress["usage"]["cost_usd"] == 0.001
        assert progress["trace"][0]["agent"] == "niche-analyst"
        finish.set()
        for _ in range(20):
            await asyncio.sleep(0)
            completed = (await client.get(f"/runs/{run_id}")).json()
            if completed["status"] == "completed":
                break
        assert completed["status"] == "completed"
