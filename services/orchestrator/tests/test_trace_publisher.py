import asyncio

from app import main
from app.models import BudgetConfig, DiscoverRun, TraceEvent, WorkflowState


class Response:
    def raise_for_status(self) -> None:
        pass


class CapturingClient:
    batches: list[list[dict]] = []

    def __init__(self, **_kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args) -> None:
        pass

    async def post(self, _url: str, json: dict) -> Response:
        self.batches.append(json["records"])
        return Response()


def run_with_events(count: int) -> DiscoverRun:
    return DiscoverRun(
        run_id="run_publish", status="completed", state=WorkflowState.COMPLETED,
        budget=BudgetConfig(),
        trace=[
            TraceEvent(run_id="run_publish", step_id=index, agent="test", kind="decision")
            for index in range(1, count + 1)
        ],
    )


def test_resumed_attempts_receive_collision_free_global_steps(monkeypatch) -> None:
    monkeypatch.setenv("AGENTICOPS_URL", "http://agenticops:8009")
    monkeypatch.setattr(main.httpx, "AsyncClient", CapturingClient)
    main.published_steps.clear()
    main.published_source_lengths.clear()
    CapturingClient.batches.clear()

    asyncio.run(main.publish_trace(run_with_events(2)))
    asyncio.run(main.publish_trace(run_with_events(1), new_attempt=True))
    asyncio.run(main.publish_trace(run_with_events(2)))

    assert [[item["step_id"] for item in batch] for batch in CapturingClient.batches] == [
        [1, 2], [3], [4]
    ]
