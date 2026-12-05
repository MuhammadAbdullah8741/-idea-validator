from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Claim(BaseModel):
    objection: Literal["single_card", "low_confidence"] | None = None
    original_confidence: float | None = Field(default=None, ge=0, le=1)
    claim: str = Field(min_length=1, max_length=2000)
    category: Literal["evidence", "competition", "feasibility", "risk"]
    severity: Literal["low", "medium", "high"]
    basis: Literal["evidence", "profile"]
    evidence_ids: list[str] = Field(default_factory=list)
    profile_supported: bool = False


class CheckRequest(BaseModel):
    claims: list[Claim] = Field(min_length=1, max_length=100)
    valid_evidence_ids: list[str] = Field(max_length=500)


class ClaimResult(BaseModel):
    claim: str
    accepted: bool
    reason: str
    evidence_ids: list[str]
    injection_detected: bool = False


class CheckResponse(BaseModel):
    results: list[ClaimResult]
    critic_version: str = "critic@v2"
