# Models Score and Code Decides

Status: Accepted

## Context

The application needs model judgment for qualitative dimensions but must produce repeatable verdicts. Model output may also be invalid, omit evidence, or change between runs.

## Options

1. Ask one model for the six scores and final verdict.
2. Ask four agents for evidence-backed scores and let a deterministic engine decide.
3. Use only fixed rules for scoring and the verdict.

## Decision

Use option 2. Four M9 agents run concurrently and produce six schema-validated scores under versioned rubrics. M10 retries the configured fine-tuned endpoint once, verifies returned evidence IDs, and falls back when necessary. Missing evidence causes abstention. Only M11 applies gates, weights, thresholds, confidence, and sensitivity to choose the verdict.

## Consequences

The final decision is repeatable and testable even as scoring models change. Every stored verdict records rubric and model versions. The fallback makes development reliable but must be compared with the base, fine-tuned, and hosted models before final submission.

## AI use

The initial service contracts and fallback implementation were drafted with AI assistance and require review by both team members.
