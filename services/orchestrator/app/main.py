from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException

from .models import ApprovalRequest, DiscoverRequest, DiscoverRun, TraceEvent, WorkflowState
from .services import ServiceGateway
from .workflow import DiscoverWorkflow


services = ServiceGateway(
    analyst_url=os.getenv("ANALYST_URL", "http://analyst:8003"),
    kb_url=os.getenv("KB_URL", "http://kb:8002"),
    validators_url=os.getenv("VALIDATORS_URL", "http://validators:8005"),
    critic_url=os.getenv("CRITIC_URL", "http://critic:8010"),
)
workflow = DiscoverWorkflow(services)
runs: dict[str, DiscoverRun] = {}
requests: dict[str, DiscoverRequest] = {}
published_steps: dict[str, int] = {}
published_source_lengths: dict[str, int] = {}
artifact_attempts: dict[str, int] = {}
active_tasks: set[asyncio.Task] = set()


async def publish_trace(run: DiscoverRun, *, new_attempt: bool = False) -> None:
    base_url = os.getenv("AGENTICOPS_URL")
    if not base_url or not run.trace:
        return
    prior_total = published_steps.get(run.run_id, 0)
    prior_source_length = published_source_lengths.get(run.run_id, 0)
    if new_attempt:
        prior_source_length = 0
    attempt_offset = prior_total - prior_source_length
    events = run.trace[prior_source_length:]
    records = []
    for event in events:
        payload = event.model_dump(mode="json")
        payload["step_id"] = attempt_offset + event.step_id
        if event.parent_step is not None:
            payload["parent_step"] = attempt_offset + event.parent_step
        records.append({**payload, "service": "orchestrator"})
    if not records:
        return
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.post(
                f"{base_url.rstrip('/')}/traces/batch", json={"records": records}
            )
            response.raise_for_status()
            published_steps[run.run_id] = prior_total + len(events)
            published_source_lengths[run.run_id] = len(run.trace)
    except httpx.HTTPError:
        pass


async def publish_artifact(
    request: DiscoverRequest,
    run: DiscoverRun,
    *,
    approval_decision: bool | None = None,
) -> None:
    base_url = os.getenv("AGENTICOPS_URL")
    token = os.getenv("AGENTICOPS_TOKEN")
    if not base_url or not token:
        return
    attempt = artifact_attempts.get(run.run_id, 0) + 1
    payload = {
        "artifact_id": f"artifact_{run.run_id}_a{attempt}",
        "run_id": run.run_id,
        "workflow": "discover",
        "workflow_version": "orchestrator-discover@v1",
        "input_payload": {
            "request": request.model_dump(mode="json"),
            "approval_decision": approval_decision,
        },
        "output_payload": run.model_dump(mode="json"),
        "config_versions": {
            "trace": "trace@v1",
            "verdict": "m11@v1",
            "scoring_rubrics": "v1",
        },
        "source_commit": os.getenv("SOURCE_COMMIT"),
    }
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.post(
                f"{base_url.rstrip('/')}/artifacts",
                json=payload,
                headers={"X-AgenticOps-Token": token},
            )
            if response.status_code not in {201, 409}:
                response.raise_for_status()
            artifact_attempts[run.run_id] = attempt
    except httpx.HTTPError:
        pass

app = FastAPI(
    title="Idea Validator Orchestrator",
    version="0.1.0",
    description="Budgeted, traced Discover and Validate workflow state machines.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive", "service": "orchestrator"}


@app.get("/ready")
def ready() -> dict[str, str]:
    return {"status": "ready"}


@app.post("/discover", response_model=DiscoverRun, status_code=202)
async def discover(request: DiscoverRequest) -> DiscoverRun:
    run = await workflow.run(request)
    runs[run.run_id] = run
    requests[run.run_id] = request
    await publish_trace(run)
    await publish_artifact(request, run)
    return run


@app.post("/discover/start", response_model=DiscoverRun, status_code=202)
async def start_discover(request: DiscoverRequest) -> DiscoverRun:
    run_id = f"run_{uuid4().hex[:12]}"
    current = DiscoverRun(
        run_id=run_id, status="running", state=WorkflowState.INTAKE,
        budget=request.budget,
    )
    runs[run_id] = current
    requests[run_id] = request

    def on_progress(event: TraceEvent, usage) -> None:
        current.trace.append(event)
        current.usage = usage.model_copy(deep=True)
        current.state = {
            "niche-analyst": WorkflowState.NICHE_SELECTION,
            "ideator": WorkflowState.IDEATION,
            "skeptic-critic": WorkflowState.DEBATE,
            "validation-agents": WorkflowState.VALIDATION_QUEUE,
        }.get(event.agent, current.state)

    async def finish() -> None:
        try:
            result = await workflow.run(request, run_id=run_id, on_progress=on_progress)
        except Exception as error:
            current.status = "failed"
            current.state = WorkflowState.FAILED
            current.trace.append(TraceEvent(
                run_id=run_id, step_id=len(current.trace) + 1,
                agent="orchestrator", kind="error",
                output_summary="Discover workflow failed", error=type(error).__name__,
            ))
            await publish_trace(current)
            return
        runs[run_id] = result
        await publish_trace(result)
        await publish_artifact(request, result)

    task = asyncio.create_task(finish())
    active_tasks.add(task)
    task.add_done_callback(active_tasks.discard)
    return current


@app.get("/runs/{run_id}", response_model=DiscoverRun)
def get_run(run_id: str) -> DiscoverRun:
    if run_id not in runs:
        raise HTTPException(status_code=404, detail="Run not found")
    return runs[run_id]


@app.get("/runs/{run_id}/events", response_model=list[TraceEvent])
def get_events(run_id: str) -> list[TraceEvent]:
    if run_id not in runs:
        raise HTTPException(status_code=404, detail="Run not found")
    return runs[run_id].trace


@app.post("/runs/{run_id}/approve", response_model=DiscoverRun)
async def approve(run_id: str, decision: ApprovalRequest) -> DiscoverRun:
    current = runs.get(run_id)
    request = requests.get(run_id)
    if not current or not request:
        raise HTTPException(status_code=404, detail="Run not found")
    if current.status != "waiting_for_approval":
        raise HTTPException(status_code=409, detail="Run is not waiting for approval")
    if not decision.approved:
        declined = current.model_copy(
            update={
                "status": "failed",
                "approval_reason": "User declined the extra step",
                "trace": [
                    *current.trace,
                    TraceEvent(
                        run_id=run_id,
                        step_id=len(current.trace) + 1,
                        agent="approval-gate",
                        kind="approval",
                        input_summary="User approval decision",
                        output_summary="Additional work declined",
                    ),
                ],
            }
        )
        runs[run_id] = declined
        await publish_trace(declined)
        await publish_artifact(request, declined, approval_decision=False)
        return declined

    increased = request.model_copy(deep=True)
    increased.budget.max_cost_usd = min(
        10,
        increased.budget.max_cost_usd
        + max(current.requested_additional_cost_usd, 0.01)
        + 0.01,
    )
    increased.budget.max_steps = min(200, increased.budget.max_steps + 10)
    increased.budget.max_retrieved_items = min(
        100, increased.budget.max_retrieved_items + 20
    )
    resumed = await workflow.run(increased, run_id=run_id, approved=True)
    runs[run_id] = resumed
    requests[run_id] = increased
    await publish_trace(resumed, new_attempt=True)
    await publish_artifact(increased, resumed, approval_decision=True)
    return resumed
