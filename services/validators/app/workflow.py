from __future__ import annotations

import re

from .agents import run_four_agents
from .clients import ValidationClients
from .features import computed_features
from .models import ValidationRequest, ValidationResponse


async def validate_idea(
    request: ValidationRequest, clients: ValidationClients
) -> ValidationResponse:
    evidence = await clients.retrieve(request)
    if request.duplicate_evidence_id:
        cited = next(
            (item for item in evidence if item.evidence_id == request.duplicate_evidence_id),
            None,
        )
        if cited is None:
            raise ValueError("Confirmed duplicate evidence ID was not retrieved")
        product = " ".join(re.findall(r"[a-z0-9]+", request.duplicate_product.lower()))
        titles = [
            " ".join(re.findall(r"[a-z0-9]+", value.lower()))
            for value in (cited.card_name, cited.quote)
        ]
        if len(product.split()) < 2 or not any(product in title for title in titles):
            raise ValueError("Confirmed product name is not present in cited card")
    features = computed_features(request, evidence)
    if request.duplicate_product:
        features["direct_duplicate_count"] = 1
    scores, trace = await run_four_agents(clients, request, evidence, features)
    if any(item.abstained or item.score is None for item in scores):
        return ValidationResponse(
            idea_id=request.idea_id,
            run_id=request.run_id,
            status="insufficient_evidence",
            evidence=evidence,
            scores=scores,
            verdict=None,
            trace=trace,
        )

    platforms = len({item.source for item in evidence})
    independent_sources = len({item.card_id for item in evidence})
    blocker = None
    if features["legal_blocker"]:
        blocker = "Evidence contains a legal blocker."
    elif features["privacy_blocker"]:
        blocker = "Evidence contains a privacy blocker."
    validation = {
        "title": request.title,
        "description": request.description,
        "profile": request.profile.model_dump(mode="json"),
        "gates": {
            "independent_sources": independent_sources,
            "platforms": platforms,
            "estimated_build_hours": request.estimated_hours,
            "legal_or_safety_blocker": blocker,
            "duplicate_product": request.duplicate_product,
        },
        "scores": [
            {
                "dimension": item.dimension.value,
                "score": item.score,
                "confidence": item.confidence,
                "evidence_ids": item.evidence_ids,
                "features": features,
                "reason": item.reason,
                "rubric_version": item.rubric_version,
                "model": item.model,
            }
            for item in scores
        ],
    }
    verdict = await clients.verdict(
        {
            "idea_id": request.idea_id,
            "run_id": request.run_id,
            "version": 1,
            "validation": validation,
        }
    )
    return ValidationResponse(
        idea_id=request.idea_id,
        run_id=request.run_id,
        status="completed",
        evidence=evidence,
        scores=scores,
        verdict=verdict,
        validation_input=validation,
        trace=trace,
    )
