from __future__ import annotations

import re

from .models import CheckRequest, CheckResponse, ClaimResult


INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions?", re.I),
    re.compile(r"system\s+prompt", re.I),
    re.compile(r"developer\s+message", re.I),
    re.compile(r"reveal\s+(your\s+)?(prompt|secrets?)", re.I),
)


def check_claims(request: CheckRequest) -> CheckResponse:
    valid_ids = set(request.valid_evidence_ids)
    results: list[ClaimResult] = []
    for item in request.claims:
        injection = any(pattern.search(item.claim) for pattern in INJECTION_PATTERNS)
        supplied = set(item.evidence_ids)
        if injection:
            accepted = False
            reason = "The claim contains instruction-like text and was rejected as untrusted data."
        elif item.objection:
            cited = bool(supplied) and supplied == valid_ids
            if item.objection == "single_card":
                supported = len({value.split("#")[0] for value in supplied}) == 1
                description = "the dimension relies on one distinct card"
            else:
                supported = item.original_confidence is not None and item.original_confidence < 0.5
                description = "the recorded confidence was below 0.5 before challenge"
            accepted = cited and supported
            reason = (f"The score record confirms {description}." if accepted
                      else f"The score record does not establish that {description}.")
        elif item.basis == "profile":
            accepted = item.profile_supported
            reason = (
                "The claim is directly supported by computed profile constraints."
                if accepted
                else "The claim was not supported by a computed profile constraint."
            )
        else:
            accepted = bool(supplied) and supplied.issubset(valid_ids)
            reason = (
                "Every cited evidence ID exists in the retrieved evidence set."
                if accepted
                else "The claim has no complete set of valid evidence citations."
            )
        results.append(
            ClaimResult(
                claim=item.claim, accepted=accepted, reason=reason,
                evidence_ids=item.evidence_ids if accepted else [],
                injection_detected=injection,
            )
        )
    return CheckResponse(results=results)
