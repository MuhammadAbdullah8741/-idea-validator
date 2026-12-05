# ADR 0005: Observability is not a workflow dependency

## Status

Accepted

## Context

Every agent decision must be traceable, but making the central trace collector a synchronous success dependency would cause otherwise valid user workflows to fail during an observability outage. Trace retries can also duplicate events, and resumed workflows can reuse local step numbers.

## Decision

M13 accepts idempotent trace batches keyed by run, service, and globally adjusted step. Publishers use a short timeout and never convert telemetry failure into workflow failure. Resumed attempts receive a step offset so their events remain ordered and collision-free.

Prompt versions and evaluation IDs are immutable. Activation is a separate audited operation. Metrics and alerts derive only from stored trace fields. Trace summaries exclude secrets and full raw inputs.

## Consequences

The product remains available when M13 is unavailable, at the cost of a possible observability gap. Central storage can be retried safely. Exact replay will require separately versioned, access-controlled run artifacts rather than unsafe reconstruction from logs.
