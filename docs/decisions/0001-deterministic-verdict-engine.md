# Deterministic Verdict Engine

Status: Accepted

## Context

Model-generated verdicts can drift and are difficult to test. The project specification requires models to provide evidence-backed scores while ordinary code determines the final verdict.

## Options

1. Ask a hosted model to produce the final verdict.
2. Ask the fine-tuned scorer model to produce the final verdict.
3. Use a deterministic engine with versioned weights, gates, floors, and thresholds.

## Decision

Use option 3. M11 is implemented as a pure, unit-tested Python module. It receives six scored dimensions and profile constraints and never invokes a model or external service.

## Consequences

The result is repeatable and explainable. Threshold and weight changes require versioning and evaluation against a labelled set. Model quality still affects dimension scores, so evidence checks and confidence-based abstention remain necessary.

## AI use

The initial record and engine implementation were drafted with AI assistance and must be reviewed by both team members before submission.
