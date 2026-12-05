from __future__ import annotations

import asyncio
from collections.abc import Callable
from uuid import uuid4

import httpx

from .agents import critic_check, generate_ideas, skeptic_objections
from .budget import BudgetExceeded, BudgetTracker
from .models import (
    DiscoverRequest,
    DiscoverRun,
    IdeaCandidate,
    TraceEvent,
    BudgetUsage,
    WorkflowState,
)
from .services import ServiceGateway


class DiscoverWorkflow:
    def __init__(self, services: ServiceGateway) -> None:
        self.services = services

    async def run(
        self,
        request: DiscoverRequest,
        *,
        run_id: str | None = None,
        approved: bool = False,
        on_progress: Callable[[TraceEvent, BudgetUsage], None] | None = None,
    ) -> DiscoverRun:
        run_id = run_id or f"run_{uuid4().hex[:12]}"
        tracker = BudgetTracker(request.budget.model_copy(deep=True))
        trace: list[TraceEvent] = []

        def event(
            agent: str,
            kind: str,
            output: str,
            *,
            tool: str | None = None,
            cost: float = 0,
            retries: int = 0,
            latency: int = 0,
        ) -> None:
            item = TraceEvent(
                    run_id=run_id,
                    step_id=len(trace) + 1,
                    agent=agent,
                    kind=kind,
                    tool=tool,
                    output_summary=output,
                    cost_usd=cost,
                    retries=retries,
                    latency_ms=latency,
                )
            trace.append(item)
            if on_progress:
                on_progress(item, tracker.usage)

        event("orchestrator", "decision", "Profile and request accepted")
        try:
            if request.deep_search:
                deep_cost = 0.02
                if not approved and tracker.config.max_cost_usd < deep_cost:
                    return self._waiting(
                        request,
                        run_id,
                        tracker,
                        trace,
                        "Deep search needs approval before exceeding the configured cost budget.",
                        deep_cost - tracker.config.max_cost_usd,
                    )
                if approved:
                    tracker.config.max_cost_usd = max(
                        tracker.config.max_cost_usd, deep_cost + 0.01
                    )
                    event("orchestrator", "approval", "User approved deep search")
                tracker.charge(cost=deep_cost)
                event(
                    "orchestrator",
                    "decision",
                    "Deep-search budget reserved",
                    cost=deep_cost,
                )

            tracker.charge(cost=0.001)
            analysis, retries, latency = await self.services.analyse()
            event(
                "niche-analyst",
                "tool_call",
                f"Received {len(analysis.get('niches', []))} niches",
                tool="analyst.analyse-kb",
                cost=0.001,
                retries=retries,
                latency=latency,
            )
            niche_record = self._select_niche(request, analysis.get("niches", []))
            selected_niche = niche_record.get("name", request.niche or "general")
            gaps = niche_record.get("gaps", [])
            source_count = int(niche_record.get("source_count", 0))
            event("orchestrator", "decision", f"Selected niche {selected_niche}")

            limit = min(request.budget.max_retrieved_items, 20)
            query = (
                f"{selected_niche} {gaps[0] if gaps else 'problems missing features'}"
            )
            tracker.charge(cost=0.002, retrieved_items=limit)
            search, retries, latency = await self.services.search(query, limit)
            results = search.get("results", [])
            evidence_ids = [item["evidence_id"] for item in results]
            actual_sources = len(
                {item.get("source") for item in results if item.get("source")}
            )
            source_count = max(source_count, actual_sources)
            event(
                "orchestrator",
                "tool_call",
                f"Retrieved {len(results)} evidence chunks",
                tool="kb.search",
                cost=0.002,
                retries=retries,
                latency=latency,
            )

            tracker.charge(cost=0.001)
            ideas = generate_ideas(
                selected_niche,
                gaps,
                evidence_ids,
                request.profile,
                request.max_ideas,
            )
            event(
                "ideator",
                "decision",
                f"Generated {len(ideas)} profile-aware ideas",
                cost=0.001,
            )

            survivors, dropped = await self._debate(
                request, ideas, set(evidence_ids), source_count, tracker, trace, run_id,
                on_progress,
            )
            await self._validate_survivors(
                request, survivors, tracker, trace, run_id, on_progress
            )
            survivors.sort(key=lambda idea: idea.fit_score, reverse=True)
            event(
                "orchestrator",
                "decision",
                f"Queued {len(survivors)} survivors for M9 validation",
            )
            return DiscoverRun(
                run_id=run_id,
                status="completed",
                state=WorkflowState.COMPLETED,
                selected_niche=selected_niche,
                ideas=survivors,
                dropped_ideas=dropped,
                budget=request.budget,
                usage=tracker.usage,
                trace=trace,
            )
        except BudgetExceeded as error:
            return self._waiting(
                request,
                run_id,
                tracker,
                trace,
                error.reason,
                error.additional_cost,
            )
        except httpx.HTTPError as error:
            event("orchestrator", "error", "A dependency failed after retries")
            trace[-1].error = type(error).__name__
            return DiscoverRun(
                run_id=run_id,
                status="failed",
                state=WorkflowState.FAILED,
                budget=request.budget,
                usage=tracker.usage,
                trace=trace,
            )

    @staticmethod
    def _select_niche(request: DiscoverRequest, niches: list[dict]) -> dict:
        if request.niche:
            return next(
                (
                    item
                    for item in niches
                    if item.get("name", "").lower() == request.niche.lower()
                ),
                {"name": request.niche, "gaps": [], "source_count": 0},
            )
        interests = {item.lower() for item in request.profile.interests}
        matching = [
            item for item in niches if item.get("name", "").lower() in interests
        ]
        return (
            matching or niches or [{"name": "general", "gaps": [], "source_count": 0}]
        )[0]

    async def _debate(
        self,
        request: DiscoverRequest,
        ideas: list[IdeaCandidate],
        valid_evidence_ids: set[str],
        source_count: int,
        tracker: BudgetTracker,
        trace: list[TraceEvent],
        run_id: str,
        on_progress: Callable[[TraceEvent, BudgetUsage], None] | None = None,
    ) -> tuple[list[IdeaCandidate], list[IdeaCandidate]]:
        survivors = list(ideas)
        dropped: list[IdeaCandidate] = []
        for round_number in range(1, request.max_debate_rounds + 1):
            if not survivors:
                break
            tracker.charge(cost=0.001)
            next_round: list[IdeaCandidate] = []
            round_retries = 0
            round_latency = 0
            for idea in survivors:
                objections = skeptic_objections(
                    idea, round_number, source_count, request.profile
                )
                if self.services.critic_url:
                    response, retries, latency = await self.services.check_claims(
                        {
                            "claims": [
                                {
                                    **objection.model_dump(mode="json"),
                                    "profile_supported": objection.basis == "profile",
                                }
                                for objection in objections
                            ],
                            "valid_evidence_ids": sorted(valid_evidence_ids),
                        }
                    )
                    round_retries += retries
                    round_latency = max(round_latency, latency)
                    checked = [
                        objection.model_copy(
                            update={
                                "accepted": result["accepted"],
                                "evidence_ids": result["evidence_ids"],
                                "critic_reason": result["reason"],
                            }
                        )
                        for objection, result in zip(
                            objections, response["results"], strict=True
                        )
                    ]
                else:
                    checked = [
                        critic_check(objection, valid_evidence_ids)
                        for objection in objections
                    ]
                idea.objections.extend(checked)
                defeated = any(
                    objection.accepted and objection.severity == "high"
                    for objection in checked
                )
                if defeated:
                    idea.status = "dropped"
                    dropped.append(idea)
                else:
                    next_round.append(idea)
            survivors = next_round
            item = TraceEvent(
                    run_id=run_id,
                    step_id=len(trace) + 1,
                    agent="skeptic-critic",
                    kind="tool_call" if self.services.critic_url else "decision",
                    tool="critic.check" if self.services.critic_url else None,
                    output_summary=(
                        f"Round {round_number}: {len(survivors)} survived, "
                        f"{len(dropped)} total dropped"
                    ),
                    cost_usd=0.001,
                    retries=round_retries,
                    latency_ms=round_latency,
                )
            trace.append(item)
            if on_progress:
                on_progress(item, tracker.usage)
        return survivors, dropped

    async def _validate_survivors(
        self,
        request: DiscoverRequest,
        survivors: list[IdeaCandidate],
        tracker: BudgetTracker,
        trace: list[TraceEvent],
        run_id: str,
        on_progress: Callable[[TraceEvent, BudgetUsage], None] | None = None,
    ) -> None:
        if not survivors:
            return
        if not self.services.validators_url:
            for idea in survivors:
                idea.status = "pending_validation"
            return
        cost = 0.002 * len(survivors)
        tracker.charge(cost=cost)
        calls = [
            self.services.validate(
                {
                    "idea_id": idea.idea_id,
                    "run_id": run_id,
                    "title": idea.title,
                    "description": idea.description,
                    "niche": idea.niche,
                    "estimated_hours": idea.estimated_hours,
                    "profile": request.profile.model_dump(mode="json"),
                }
            )
            for idea in survivors
        ]
        results = await asyncio.gather(*calls)
        retries = 0
        latency = 0
        for idea, (validation, call_retries, call_latency) in zip(
            survivors, results, strict=True
        ):
            idea.validation = validation
            idea.status = (
                "validated"
                if validation.get("status") == "completed"
                else "pending_validation"
            )
            retries += call_retries
            latency = max(latency, call_latency)
        item = TraceEvent(
                run_id=run_id,
                step_id=len(trace) + 1,
                agent="validation-agents",
                kind="tool_call",
                tool="validators.validate",
                output_summary=f"Validated {len(survivors)} ideas in parallel",
                cost_usd=cost,
                retries=retries,
                latency_ms=latency,
            )
        trace.append(item)
        if on_progress:
            on_progress(item, tracker.usage)

    @staticmethod
    def _waiting(
        request: DiscoverRequest,
        run_id: str,
        tracker: BudgetTracker,
        trace: list[TraceEvent],
        reason: str,
        additional_cost: float,
    ) -> DiscoverRun:
        trace.append(
            TraceEvent(
                run_id=run_id,
                step_id=len(trace) + 1,
                agent="orchestrator",
                kind="approval",
                output_summary=reason,
            )
        )
        return DiscoverRun(
            run_id=run_id,
            status="waiting_for_approval",
            state=WorkflowState.WAITING_FOR_APPROVAL,
            approval_reason=reason,
            requested_additional_cost_usd=round(max(0, additional_cost), 4),
            budget=request.budget,
            usage=tracker.usage,
            trace=trace,
        )
