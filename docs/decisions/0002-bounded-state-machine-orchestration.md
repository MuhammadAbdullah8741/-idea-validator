# Bounded State Machine Orchestration

Status: Accepted

## Context

An open-ended agent loop can retry, debate, retrieve, and spend without a predictable stopping condition. The project requires testable workflows, explicit budgets, limited debate rounds, approval before expensive work, and a trace of every decision.

## Options

1. One large prompt that asks a model to run the complete workflow.
2. A free-form supervisor agent that decides its next action dynamically.
3. A deterministic state machine that invokes bounded agents and services.

## Decision

Use option 3. M3 owns explicit workflow states, maximum retries, a maximum of three debate rounds, step/retrieval/cost budgets, and approval pauses. Agent functions can propose ideas or objections, but the state machine controls execution and the Critic removes unsupported objections.

## Consequences

The workflow is replayable and straightforward to test. Adding a new step requires an explicit state transition and budget estimate. The current generators are deterministic placeholders and can later call registered models without changing the orchestration contract.

## AI use

The initial state machine and record were drafted with AI assistance and require review by both team members.
