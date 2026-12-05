from __future__ import annotations

import asyncio

from .clients import ValidationClients
from .models import (
    AgentTrace,
    Dimension,
    DimensionScore,
    Evidence,
    ValidationRequest,
)


async def run_agent(
    name: str,
    dimensions: list[Dimension],
    clients: ValidationClients,
    request: ValidationRequest,
    evidence: list[Evidence],
    features: dict,
) -> tuple[list[DimensionScore], AgentTrace]:
    scores = await asyncio.gather(
        *(
            clients.score(dimension, request, evidence, features)
            for dimension in dimensions
        )
    )
    abstained = any(item.abstained or item.score is None for item in scores)
    return list(scores), AgentTrace(
        agent=name,
        dimensions=dimensions,
        status="abstained" if abstained else "completed",
        model_calls=len(dimensions),
    )


async def run_four_agents(
    clients: ValidationClients,
    request: ValidationRequest,
    evidence: list[Evidence],
    features: dict,
) -> tuple[list[DimensionScore], list[AgentTrace]]:
    groups = [
        ("demand-pain-scorer", [Dimension.DEMAND_PAIN]),
        (
            "competition-differentiation-scorer",
            [Dimension.COMPETITION, Dimension.DIFFERENTIATION],
        ),
        ("feasibility-learning-scorer", [Dimension.FEASIBILITY, Dimension.LEARNING]),
        ("risk-scorer", [Dimension.RISK]),
    ]
    results = await asyncio.gather(
        *(
            run_agent(name, dimensions, clients, request, evidence, features)
            for name, dimensions in groups
        )
    )
    scores = [score for group_scores, _ in results for score in group_scores]
    traces = [trace for _, trace in results]
    scores.sort(key=lambda item: list(Dimension).index(item.dimension))
    return scores, traces
