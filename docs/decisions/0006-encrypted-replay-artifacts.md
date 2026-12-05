# ADR 0006: Encrypted, authenticated replay artifacts

## Status

Accepted

## Context

Exact input replay cannot be implemented safely from ordinary traces. Discover profiles and validation requests may contain personal or commercially sensitive information, while trace summaries are intentionally low detail. Live evidence and cache state can also change after the original run.

## Decision

M13 stores replay snapshots in a separate immutable table. The full input, output, and configuration-version map are serialized canonically, hashed with SHA-256, authenticated and encrypted with Fernet, and never returned by trace endpoints. Artifact reads and writes require a constant-time checked service token. Missing token or key configuration fails closed.

The replay CLI defaults to verification only. Execution requires an exact workflow-version match and reports functional drift separately from operational drift. Approval-transition artifacts remain verification-only because replaying them without their preceding state would be misleading.

## Consequences

The system can reproduce the same request and detect changed outcomes without exposing raw inputs in logs. Operators must back up and protect the encryption key; losing it makes artifacts unrecoverable. Live-source changes may still create legitimate drift, which the report surfaces rather than hiding.
