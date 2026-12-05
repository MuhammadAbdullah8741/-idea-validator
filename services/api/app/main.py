from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .models import (
    AuthResponse,
    ChallengeRequest,
    ChallengeResult,
    EffortScenario,
    LoginRequest,
    RegisterRequest,
    RunRecord,
    StudentProfile,
    ValidateRequest,
    VerdictResult,
    WhatIfRequest,
)
from .cache import cache
from .database import SessionLocal
from .store import store
from .verdict_engine import evaluate


app = FastAPI(
    title="Idea Validator API",
    version="0.1.0",
    description="Evidence-backed project idea validation with a deterministic verdict engine.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def orchestrator_request(method: str, path: str, payload: dict | None = None):
    base_url = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8004").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(method, f"{base_url}{path}", json=payload)
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="Orchestrator unavailable"
        ) from error
    if response.status_code >= 400:
        detail = response.json().get("detail", "Orchestrator request failed")
        raise HTTPException(status_code=response.status_code, detail=detail)
    return response.json()


async def validators_request(payload: dict):
    base_url = os.getenv("VALIDATORS_URL", "http://validators:8005").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{base_url}/validate", json=payload)
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="Validators unavailable") from error
    if response.status_code >= 400:
        detail = response.json().get("detail", "Validation request failed")
        raise HTTPException(status_code=response.status_code, detail=detail)
    return response.json()


async def critic_request(payload: dict) -> dict:
    base_url = os.getenv("CRITIC_URL", "http://critic:8010").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(f"{base_url}/check", json=payload)
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="Critic unavailable") from error
    if response.status_code >= 400:
        raise HTTPException(status_code=response.status_code, detail="Critic rejected request")
    return response.json()


def publish_trace(run_id: str, events: list[dict[str, object]]) -> None:
    base_url = os.getenv("AGENTICOPS_URL")
    if not base_url:
        return
    records = [
        {
            "run_id": run_id,
            "step_id": int(event["step"]),
            "agent": str(event["agent"]),
            "kind": str(event["kind"]),
            "output_summary": str(event.get("message", "")),
            "cache_hit": bool(event.get("cache_hit", False)),
            "ts": datetime.now(timezone.utc).isoformat(),
            "service": "api",
        }
        for event in events
    ]
    try:
        with httpx.Client(timeout=2) as client:
            client.post(f"{base_url.rstrip('/')}/traces/batch", json={"records": records})
    except httpx.HTTPError:
        pass


def publish_artifact(request: ValidateRequest, record: RunRecord) -> None:
    base_url = os.getenv("AGENTICOPS_URL")
    token = os.getenv("AGENTICOPS_TOKEN")
    if not base_url or not token:
        return
    payload = {
        "artifact_id": f"artifact_{record.run_id}_validate_a1",
        "run_id": record.run_id,
        "workflow": "validate",
        "workflow_version": "api-validate@v1",
        "input_payload": {"request": request.model_dump(mode="json")},
        "output_payload": record.model_dump(mode="json"),
        "config_versions": {
            "verdict": "m11@v1",
            "trace": "trace@v1",
            "rubrics": "v1",
        },
        "source_commit": os.getenv("SOURCE_COMMIT"),
    }
    try:
        with httpx.Client(timeout=3) as client:
            response = client.post(
                f"{base_url.rstrip('/')}/artifacts",
                json=payload,
                headers={"X-AgenticOps-Token": token},
            )
            if response.status_code not in {201, 409}:
                response.raise_for_status()
    except httpx.HTTPError:
        pass


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    user_id = store.user_for_token(authorization.removeprefix("Bearer ").strip())
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid access token")
    return user_id


@app.get("/health", tags=["platform"])
def health() -> dict[str, str]:
    return {"status": "alive", "service": "gateway"}


@app.get("/ready", tags=["platform"])
def ready() -> dict[str, str]:
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
    except Exception as error:
        raise HTTPException(status_code=503, detail="Database unavailable") from error
    return {
        "status": "ready",
        "database": "ready",
        "redis": "ready" if cache.available() else "optional-unavailable",
    }


@app.get("/metrics", tags=["platform"])
def metrics() -> dict[str, int]:
    return {
        "idea_validator_runs_total": store.count_runs(),
        "idea_validator_users_total": store.count_users(),
        "idea_validator_redis_available": int(cache.available()),
    }


@app.post("/auth/register", response_model=AuthResponse, status_code=201, tags=["auth"])
def register(request: RegisterRequest) -> AuthResponse:
    try:
        user_id, token = store.register(str(request.email), request.password)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return AuthResponse(user_id=user_id, access_token=token)


@app.post("/auth/login", response_model=AuthResponse, tags=["auth"])
def login(request: LoginRequest) -> AuthResponse:
    try:
        user_id, token = store.login(str(request.email), request.password)
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    return AuthResponse(user_id=user_id, access_token=token)


@app.get("/profile", response_model=StudentProfile, tags=["profile"])
def get_profile(user_id: str = Depends(current_user)) -> StudentProfile:
    profile = store.get_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile


@app.put("/profile", response_model=StudentProfile, tags=["profile"])
def update_profile(
    profile: StudentProfile, user_id: str = Depends(current_user)
) -> StudentProfile:
    updated = profile.model_copy(update={"user_id": user_id})
    return store.save_profile(updated)


@app.post("/validate", response_model=RunRecord, status_code=202, tags=["runs"])
def validate(request: ValidateRequest) -> RunRecord:
    run_id = f"run_{uuid4().hex[:10]}"
    cache_key = (
        "verdict:m11@v1:r1:w1:"
        + hashlib.sha256(request.model_dump_json().encode()).hexdigest()
    )
    cached_payload = cache.get_json(cache_key)
    cache_hit = cached_payload is not None
    events: list[dict[str, object]] = [
        {
            "step": 1,
            "agent": "intake",
            "kind": "decision",
            "message": "Request validated",
        },
        {
            "step": 2,
            "agent": "verdict-engine",
            "kind": "decision",
            "message": "Cached verdict loaded" if cache_hit else "Hard gates checked",
            "cache_hit": cache_hit,
        },
    ]
    if cached_payload:
        result = VerdictResult.model_validate(cached_payload).model_copy(
            update={"run_id": run_id, "idea_id": f"idea_{uuid4().hex[:10]}"}
        )
    else:
        result = evaluate(request, run_id=run_id)
        cache.set_json(cache_key, result.model_dump(mode="json"))
    events.append(
        {
            "step": 3,
            "agent": "verdict-engine",
            "kind": "decision",
            "message": f"Deterministic verdict: {result.verdict.value}",
        }
    )
    record = RunRecord(run_id=run_id, status="completed", result=result, events=events)
    store.save_run(record, request)
    publish_trace(run_id, events)
    publish_artifact(request, record)
    return record


@app.post("/validate/agents", status_code=202, tags=["runs"])
async def validate_with_agents(payload: dict):
    from sqlalchemy.exc import IntegrityError

    response = await validators_request(payload)
    validation = response.pop("validation_input", None)
    verdict = response.get("verdict")
    if verdict and not validation:
        raise HTTPException(502, "Validator omitted the inputs used to compute the verdict")
    record = RunRecord(
        run_id=response["run_id"], status="completed",
        result=VerdictResult.model_validate(verdict) if verdict else None,
        events=[{"step": i, "agent": event["agent"], "kind": "decision",
                 "message": event["status"]} for i, event in enumerate(response["trace"], 1)],
    )
    try:
        store.save_run(record, ValidateRequest.model_validate(validation) if validation else None)
    except IntegrityError as error:
        raise HTTPException(409, "Run or idea ID already exists") from error
    return response


@app.post("/discover", status_code=202, tags=["runs"])
async def discover(payload: dict):
    return await orchestrator_request("POST", "/discover", payload)


@app.post("/discover/start", status_code=202, tags=["runs"])
async def start_discover(payload: dict):
    return await orchestrator_request("POST", "/discover/start", payload)


@app.get("/discover/runs/{run_id}", tags=["runs"])
async def get_discover_run(run_id: str):
    return await orchestrator_request("GET", f"/runs/{run_id}")


@app.get("/discover/runs/{run_id}/events", tags=["runs"])
async def get_discover_events(run_id: str):
    return await orchestrator_request("GET", f"/runs/{run_id}/events")


@app.post("/discover/runs/{run_id}/approve", tags=["runs"])
async def approve_discover_run(run_id: str, payload: dict):
    return await orchestrator_request("POST", f"/runs/{run_id}/approve", payload)


@app.get("/runs/{run_id}", response_model=RunRecord, tags=["runs"])
def get_run(run_id: str) -> RunRecord:
    record = store.get_run(run_id)
    if not record:
        raise HTTPException(status_code=404, detail="Run not found")
    return record


@app.get("/runs/{run_id}/events", tags=["runs"])
def get_run_events(run_id: str) -> list[dict[str, object]]:
    record = store.get_run(run_id)
    if not record:
        raise HTTPException(status_code=404, detail="Run not found")
    return record.events


@app.post("/runs/{run_id}/approve", tags=["runs"])
def approve_run(run_id: str, approved: bool) -> dict[str, str | bool]:
    record = store.get_run(run_id)
    if not record:
        raise HTTPException(status_code=404, detail="Run not found")
    return {"run_id": run_id, "approved": approved, "status": record.status}


@app.get("/ideas", response_model=list[VerdictResult], tags=["ideas"])
def list_ideas() -> list[VerdictResult]:
    return store.list_ideas()


@app.get("/ideas/compare", response_model=list[VerdictResult], tags=["ideas"])
def compare_ideas(
    idea_id: list[str] = Query(min_length=2, max_length=10),
    version: list[int] | None = Query(default=None),
) -> list[VerdictResult]:
    if version is not None and len(version) != len(idea_id):
        raise HTTPException(422, "Provide one version per selected idea")
    latest: list[VerdictResult] = []
    missing: list[str] = []
    for index, value in enumerate(idea_id):
        versions = store.list_ideas(value)
        if version is not None:
            versions = [item for item in versions if item.version == version[index]]
        if versions:
            latest.append(versions[0])
        else:
            missing.append(value)
    if missing:
        raise HTTPException(status_code=404, detail=f"Ideas not found: {', '.join(missing)}")
    return latest


@app.get(
    "/ideas/{idea_id}/versions", response_model=list[VerdictResult], tags=["ideas"]
)
def idea_versions(idea_id: str) -> list[VerdictResult]:
    versions = store.list_ideas(idea_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Idea not found")
    return versions


@app.post(
    "/ideas/{idea_id}/challenge", response_model=ChallengeResult, tags=["ideas"]
)
async def challenge_idea(
    idea_id: str, request: ChallengeRequest
) -> ChallengeResult:
    versions = store.list_ideas(idea_id)
    if not versions:
        raise HTTPException(status_code=404, detail="Idea not found")
    valid_ids = {
        evidence_id
        for score in versions[0].scores
        for evidence_id in score.evidence_ids
    }
    latest = versions[0]
    claim = request.claim
    details = {}
    target = None
    if request.objection:
        if request.version != latest.version:
            raise HTTPException(409, "Reload the latest verdict before challenging it")
        target = next((s for s in latest.scores if s.dimension == request.dimension), None)
        if target is None:
            raise HTTPException(422, "Select a dimension to challenge")
        valid_ids = set(target.evidence_ids)
        prior = store.get_run(latest.run_id)
        previous = [e for e in prior.events if e.get("kind") == "challenge"] if prior else []
        applied = [e for e in previous if e.get("dimension") == target.dimension.value]
        if any(e["objection"] == request.objection for e in applied):
            raise HTTPException(409, "This objection has already been applied")
        baseline = applied[0]["original_confidence"] if applied else target.confidence
        details = {"objection": request.objection, "original_confidence": baseline}
        claim = ("All cited chunks for this score come from one card." if request.objection == "single_card"
                 else "The scorer initially reported confidence below 0.5.")
    if not claim:
        raise HTTPException(422, "Provide a claim or select an objection")
    result = await critic_request(
        {
            "claims": [
                {
                    **details, "claim": claim,
                    "category": "evidence",
                    "severity": "medium",
                    "basis": "evidence",
                    "evidence_ids": sorted(valid_ids) if target else request.evidence_ids,
                }
            ],
            "valid_evidence_ids": sorted(valid_ids),
        }
    )
    checked = result["results"][0]
    if target and result["critic_version"] == "critic@v1":
        raise HTTPException(503, "Update the Critic service to enable score challenges")
    revised = None
    if checked["accepted"] and target:
        original = (prior.validation_input if prior else None) or store.get_request(idea_id)
        if original is None:
            raise HTTPException(409, "Saved validation inputs are unavailable")
        adjusted = target.model_copy(update={
            "score": max(0, target.score - 0.5), "confidence": max(0, round(target.confidence - 0.1, 4)),
        })
        updated = original.model_copy(update={"scores": [
            adjusted if s.dimension == target.dimension else s for s in latest.scores
        ]})
        run_id = "challenge_" + hashlib.sha256(latest.run_id.encode()).hexdigest()[:40]
        revised = evaluate(updated, run_id=run_id).model_copy(update={"idea_id": idea_id, "version": latest.version + 1})
        from sqlalchemy.exc import IntegrityError
        try:
            store.save_run(RunRecord(run_id=run_id, status="completed", result=revised, validation_input=updated,
                events=[*previous, {"kind": "challenge", "agent": "critic", "step": len(previous)+1,
                    "dimension": target.dimension.value, **details, "message": checked["reason"]}]))
        except IntegrityError as error:
            raise HTTPException(409, "A challenge already updated this version") from error
    return ChallengeResult(
        verdict=revised, idea_id=idea_id, claim=claim, accepted=checked["accepted"],
        reason=checked["reason"], evidence_ids=checked["evidence_ids"],
        critic_version=result["critic_version"],
    )


@app.post("/ideas/{idea_id}/whatif/effort", response_model=VerdictResult, tags=["ideas"])
async def rescore_effort(idea_id: str, scenario: EffortScenario) -> VerdictResult:
    original = store.get_request(idea_id)
    if original is None:
        raise HTTPException(404, "Idea not found")
    run_id = f"run_{uuid4().hex[:10]}"
    scored = await validators_request({
        "idea_id": idea_id, "run_id": run_id, "title": original.title,
        "description": original.description, "profile": original.profile.model_dump(mode="json"),
        "estimated_hours": scenario.estimated_hours,
    })
    if not scored.get("verdict"):
        raise HTTPException(422, "The scorers abstained for this scenario")
    version = 1 + max(v.version for v in store.list_ideas(idea_id))
    result = VerdictResult.model_validate(scored["verdict"]).model_copy(update={"version": version})
    store.save_run(RunRecord(run_id=run_id, status="completed", result=result,
        validation_input=ValidateRequest.model_validate(scored["validation_input"]), events=[
        {"step": 1, "agent": "validators", "kind": "decision",
         "message": "Rescored effort scenario", "estimated_hours": scenario.estimated_hours}
    ]))
    return result


@app.post("/ideas/{idea_id}/whatif", response_model=VerdictResult, tags=["ideas"])
def what_if(idea_id: str, request: WhatIfRequest) -> VerdictResult:
    original = store.get_request(idea_id)
    if not original:
        raise HTTPException(status_code=404, detail="Idea not found")
    changed_request = original.model_copy(update={"scores": request.scores})
    result = evaluate(changed_request)
    version = 1 + max(v.version for v in store.list_ideas(idea_id))
    result = result.model_copy(update={"idea_id": idea_id, "version": version})
    record = RunRecord(
        run_id=result.run_id,
        status="completed",
        result=result,
        events=[
            {
                "step": 1,
                "agent": "verdict-engine",
                "kind": "decision",
                "message": "What-if version computed",
            }
        ],
    )
    store.save_run(record)
    return result


@app.exception_handler(ValueError)
async def value_error_handler(_request, error: ValueError):
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(error)}
    )
