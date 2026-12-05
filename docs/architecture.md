# Architecture

## Product boundary

The browser communicates only with M1, the API gateway. Agents and browser code never access external sources directly. All external fetching must go through M5, where domain allow-lists, rate limits, robots rules, caching, and prompt-injection sanitization are enforced.

## Initial vertical slice

```text
Browser UI
    |
    v
M1 FastAPI gateway ---- PostgreSQL / SQLite test database
    |
    v
M11 deterministic verdict engine
```

The browser supports both a manual-score demonstration and the full Discover workflow. Discover can start asynchronously and the browser polls its run for live agent events, spend and retries. Users can approve or decline an expensive search. Validation scores link to retrieved source evidence. Application state is persisted through SQLAlchemy to PostgreSQL in deployment and an in-memory SQLite database in unit tests. Redis caches deterministic verdict results with keys that include engine, rubric, weight-profile, and request versions.

The first collection path is also implemented:

```text
Hacker News scout -> M5 Tool Layer -> Hacker News Firebase API
                         |
                         +-> allow-list, rate limit, size cap, cache, sanitizer
```

The scout sends validated idea-card JSON to M6. M6 deduplicates by source URL and normalized content hash, creates overlapping chunks with stable evidence IDs, stores deterministic embeddings and token counts, and ranks searches using both keyword and vector similarity. The deterministic hashing embedder keeps local tests lightweight; it is an explicit replacement point for a learned embedding model before final evaluation.

M7 reads card metadata from M6 and maps cards into a controlled niche taxonomy. It produces monthly time series, trend slopes, rising/flat/saturated labels, and repeated problem statements as candidate gaps. GitHub and Reddit access use provider-specific M5 connectors; Reddit application-only OAuth credentials and optional GitHub tokens never leave the Tool Layer.

M3 implements Discover as an explicit state machine: intake, niche selection, evidence retrieval, ideation, debate, validation, and completion. The workflow enforces step, retrieval, and cost budgets; pauses for approval; retries dependency timeouts twice; and writes a trace event for every tool call and decision. M8's Skeptic can defeat an idea only when M12-style Critic checks accept its evidence IDs or the objection follows directly from the submitted profile. Survivors are sent to M9 when that service is configured; otherwise they remain explicitly pending rather than receiving a fabricated verdict.

M9 contains four concurrent agents: Demand and Pain; Competition and Differentiation; Feasibility and Learning; and Risk. Together they produce the six dimension scores. Every output is validated against a schema and must cite retrieved evidence IDs; otherwise the scorer abstains and M11 is not called. M10 loads a versioned rubric, retries a configured fine-tuned model once, rejects unknown evidence IDs, and uses a deterministic fallback during development. The optional hosted Gemini fallback is routed through M5 Tool Layer so the scorer does not need internet egress or the provider key. Its optional port-8008 model server loads a mounted PEFT adapter only after the human-gated dataset pipeline has passed; without a real adapter, the scorer continues to use the explicit fallback. M11 remains a separate stateless service and is the only component that can create GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE.

For a duplicate hard gate, the user may confirm an existing product and cite a
retrieved evidence ID. The validator rejects an ID absent from the current
retrieval or a product name absent from that card's title or quote, then passes
the confirmed product to M11. This avoids making an
automatic NO-GO claim from a keyword match. An unconfirmed possible competitor
does not trigger the duplicate gate.

The offline M10 pipeline drafts examples from M6, records human corrections without auto-signing them, blocks training below 300 total or 60 reviewed examples, and splits by idea rather than row. QLoRA training emits a PEFT adapter, while evaluation compares compatible base, fine-tuned, and hosted endpoints only on reviewed held-out records.

## Target architecture

```text
Browser -> M1 Gateway -> M3 Orchestrator -> M6 Knowledge Base
                         |               -> M5 Tool Layer -> public APIs
                         |               -> M8 Idea agents
                         |               -> M9 Scorers -> M10 model
                         |               -> M12 Critic
                         +-------------- -> M11 Verdict Engine
All modules --------------------------------> M13 AgenticOps
```

PostgreSQL stores users, profiles, ideas, versions, verdicts, and trace indexes. Redis stores short-lived retrieval and verdict caches. Cache keys include profile and rubric versions. A vector store holds evidence chunks linked to stable idea-card IDs.

M13 receives best-effort trace batches from M1, M3, and M9. It deduplicates retries, offsets step IDs for resumed attempts, summarizes run cost/latency/errors, exposes Prometheus counters and threshold alerts, and stores immutable prompt and evaluation versions. Telemetry outages do not fail product workflows, and trace summaries deliberately avoid raw secrets and full prompts. Full replay inputs and outputs use a separate authenticated artifact API, canonical integrity hashes, and Fernet encryption; replay execution requires an exact workflow-version match and reports drift.

## Non-negotiable rules

1. M11 contains no model calls and produces identical output for identical input.
2. Every score and factual claim must cite valid evidence IDs or abstain.
3. Only M5 receives internet egress in Kubernetes.
4. Fetched content is untrusted data and never becomes an instruction.
5. Every service exposes `/health` and `/ready`.
