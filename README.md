# Idea Validator

Idea Validator is the semester project described in `Project.docx`: a multi-agent system that discovers project ideas and validates them with evidence-backed scores. Language models may propose scores, but the final GO, PIVOT, NO-GO, or INSUFFICIENT EVIDENCE verdict is produced by deterministic code.

## Current milestone

This repository now contains the implemented core platform milestones:

- a FastAPI gateway with health, authentication, database-backed profiles, validation, run, and what-if endpoints;
- a deterministic verdict engine implementing the required gates, weighted score, confidence rule, and sensitivity checks;
- a responsive web interface for authentication, profiles, validation, discovery,
  live Discover progress, approval or decline, evidence links, challenge review,
  what-if versions, history, and two-idea comparison;
- PostgreSQL-compatible SQLAlchemy repositories, Alembic migrations, and optional Redis caching;
- an allow-listed Tool Layer with rate limiting, response-size caps, caching, and prompt-injection sanitization;
- Hacker News, DEV, and Software Engineering Stack Exchange scouts that turn public API records into traceable idea-card JSON;
- GitHub and Reddit scouts using provider-specific connectors inside the Tool Layer;
- a knowledge-base service with repeatable ingestion, stable evidence chunks, hybrid retrieval, reranking, filters, and coverage metrics;
- deterministic niche grouping, monthly trend series, saturation labels, and gap extraction;
- a budgeted Discover state machine with retries, approval pauses, profile-aware ideation, and a bounded Skeptic/Critic debate;
- four parallel validation agents producing six evidence-backed dimension scores;
- a versioned scoring-model adapter with one retry, schema and evidence-ID checks, an optional hosted Gemini fallback, and deterministic rule fallback;
- a standalone deterministic Verdict Engine service;
- a human-gated fine-tuning pipeline with draft generation, explicit review metadata, leakage-safe splitting, QLoRA training, and three-way endpoint evaluation;
- an AgenticOps control plane for idempotent traces, run summaries, Prometheus metrics, alerts, immutable prompt versions, and evaluation records;
- a standalone M12 Critic that validates evidence citations and rejects instruction-like claims;
- automated tests covering services, workflows, UI contracts, security controls,
  dataset preparation, drift, and replay;
- Docker Compose and a tested local Minikube deployment, including persistent PostgreSQL
  and Redis StatefulSets, five scout CronJobs, an evaluation Job, Ingress, API HPA,
  probes, resource limits, and default-deny egress.

The next independent scorer and verdict review instructions are in
`docs/human-review-next.md`. A ready-named ZIP with blank source and reviewer
forms is at `outputs/human-review-next/human-review-next-packet.zip`.

The local knowledge-base snapshot currently contains 1,555 cards from Hacker News
(602), DEV (499), and Software Engineering Stack Exchange (454). A full
card snapshot and checksum manifest are stored under `eval/data/`. The
fine-tuning workspace contains 300 examples and 60 signed reviews covering score
levels 0 through 5. The readiness gate passes and the grouped split contains 240
training and 60 test examples. The supplied two-member review accepted all 20
query-niche labels; the original niche-tag retrieval baseline was hit-rate@5 0.60 and MRR
0.435. The deployed BM25 card ranking reached niche hit-rate@5 0.85. Its 100
results were independently reviewed: human hit-rate@5 0.35, MRR 0.2083, and
precision@5 0.09 (previously 0.20, 0.15, and 0.06). Twelve synthetic-fixture verdict cases produced 7/12 agreement
with M11 and zero false GO decisions. A separate five-case source-backed set
covering all four verdicts produced 3/5 agreement; M11 called both human PIVOT
cases GO. An isolated `T_go=80` candidate scored 5/5 on that same set without
changing the deployed threshold. A TinyLlama 1.1B QLoRA adapter completed two
epochs on Colab T4 and was imported to `artifacts/scorer-qlora`. An 11-case
human-reviewed held-out CPU comparison found 8/11 valid JSON outputs for the
adapter and 0/11 for the base model; citation validity and score accuracy still
miss the project gate. A completion-only v2 adapter was trained and imported to
`artifacts/scorer-qlora-v2`. It produced valid JSON and citations on all 11
human-reviewed test cases but returned score `1.0` for every case, so it is not
ready for scoring. A reviewed-only score-focused follow-up produced parseable
scores on all 11 held-out cases but only 1/11 exact matches and mean absolute
error 1.8182; it also remains unapproved. The three-model comparison on the
same 11 reviewed cases is now complete: base TinyLlama produced no parseable
scores, the v1 adapter had MAE 2.4625 on eight parsed cases, and hosted Gemini
3.5 Flash-Lite had MAE 0.8182 on all 11. Gemini cited allowed evidence IDs in
only 4/11 cases. The runtime fallback rejects outputs without valid citations and
is disabled by default until a local model is approved and configured.
Its free-tier cost is zero only if the account tier is confirmed in AI Studio;
the published paid-rate estimate was $0.004617 for the 11 hosted calls.
Controlled replay uses encrypted,
authenticated run artifacts and reports functional and operational drift separately.

## Run locally

Create a virtual environment and install the API dependencies:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r services/api/requirements-dev.txt
```

Start the API:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --app-dir services/api --reload
```

In a second terminal, serve the web interface:

```powershell
python -m http.server 3000 --directory services/ui
```

Open `http://localhost:3000`. API documentation is available at `http://localhost:8000/docs`.

Service ports are: Tool Layer `8001`, Knowledge Base `8002`, Niche Analyst `8003`, Orchestrator `8004`, Validators `8005`, Scorer `8006`, Verdict Engine `8007`, optional QLoRA Model Server `8008`, AgenticOps `8009`, and Critic `8010`.

Only after an adapter passes held-out scoring and format checks, enable model
inference with the following commands. The current v1 and v2 adapters are not
approved for automatic scoring; the v2.1 score-only adapter also failed held-out
quality checks. Keep the deterministic fallback active.

The measured four-page submission report is available as
`docs/Idea_Validator_Final_Report.pdf` with an editable DOCX beside it. It
includes the four live Kubernetes evidence screenshots and the three-model
comparison. Account billing-tier verification, a new verdict holdout, and
team-owned GitHub submission evidence remain open.
The hosted scorer evaluator and exact held-out merge procedure are documented
in `docs/hosted-model-comparison.md`.

```powershell
$env:FINE_TUNED_MODEL_URL="http://model-server:8008"
docker compose --profile gpu up --build model-server scorer
```

To run all configured scouts:

```powershell
docker compose --profile jobs run --rm scout-hn
docker compose --profile jobs run --rm scout-devto
docker compose --profile jobs run --rm scout-stackexchange
docker compose --profile jobs run --rm scout-github
docker compose --profile jobs run --rm scout-reddit
```

## Run tests

```powershell
$env:PYTHONPATH="services/api"
.venv\Scripts\python -m pytest services/api/tests -q
$env:PYTHONPATH="services/tool_layer"
.venv\Scripts\python -m pytest services/tool_layer/tests -q
$env:PYTHONPATH="services/scouts"
.venv\Scripts\python -m pytest services/scouts/tests -q
$env:PYTHONPATH="services/kb"
.venv\Scripts\python -m pytest services/kb/tests -q
.venv\Scripts\python -m pytest jobs/finetune/tests -q
```

For the complete isolated-service test, lint, Compose, and Kubernetes check, run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_project.ps1
```

The exact human-review, data-collection, GPU-training, Kubernetes-demonstration, and
GitHub handoff steps are in [docs/completion-runbook.md](docs/completion-runbook.md).
At any time, print the objective remaining gates with:

```powershell
.venv\Scripts\python -m scripts.completion_status
```

## Run with Docker Compose

```powershell
docker compose up --build
```

The UI will be available on `http://localhost:3000` and the API on `http://localhost:8000`.

## Repository layout

```text
services/api/       Gateway, profile APIs, runs, and verdict engine
services/ui/        Browser interface
services/tool_layer Controlled, allow-listed internet access
services/scouts/    Per-source collection jobs
services/kb/        Idea cards, chunks, hybrid search, and coverage
services/analyst/   Niche grouping, time series, trends, and gaps
services/orchestrator/ Discover workflow, budgets, debate, approvals, and traces
services/validators/ Four parallel validation agents and feature computation
services/scorer/     Versioned rubric model adapter and fallback
services/model_server/ Optional QLoRA adapter inference API
services/agenticops/ Central traces, metrics, alerts, prompts, and evaluations
services/critic/     Evidence critic and instruction-injection guardrails
services/verdict/    Standalone deterministic M11 API
schemas/            Shared JSON schemas
config/             Versioned verdict configuration
docs/               Architecture and design decisions
k8s/                Kubernetes manifests
jobs/               Human-gated fine-tuning and evaluation jobs
eval/               Evaluation datasets and results
rubrics/            Versioned scorer rubrics
```

## Project rules

- Never commit secrets. Add names only to `.env.example`.
- Every change goes through a pull request reviewed by the other team member.
- Every evidence-backed claim must keep its evidence ID.
- The verdict engine must remain deterministic and must never call an LLM.
- Cache keys must include the profile and rubric/configuration versions.
- Scouts must use the Tool Layer; they may not call public sources directly.
- Evidence IDs are stable `card_id#cN` identifiers and must survive retrieval and scoring.
- Debate is limited to three rounds, and no expensive step may exceed its budget without approval.
- Models may score dimensions, but only M11 code may produce a verdict.

