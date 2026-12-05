# M13 AgenticOps

M13 is the internal control plane for agent runs. It accepts the shared `trace@v1` contract, stores events idempotently by run, service, and step, and exposes run summaries plus Prometheus-format counters.

It also owns two immutable registries:

- prompt name/version pairs, activated explicitly so prompt changes are auditable;
- evaluation IDs containing model, dataset version, metrics, pass/fail status, and notes.

`GET /alerts` evaluates configurable error-rate, average-latency, and total-cost thresholds. Trace publishing is best-effort: an M13 outage must not fail Discover or Validate.

The service stores summaries rather than raw secrets or full prompts inside trace events. Replay inputs and original outputs are stored separately as immutable Fernet-encrypted artifacts. Artifact reads and writes require `X-AgenticOps-Token`; the endpoints fail closed when the token or encryption key is absent.

Generate a local encryption key and a separate service token, then place them in the uncommitted `.env` file:

```powershell
.venv\Scripts\python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Verify an artifact without executing it:

```powershell
$env:AGENTICOPS_TOKEN="your-secret-token"
.venv\Scripts\python -m jobs.replay_run artifact_run_id_a1
```

Add `--execute` only when the stored workflow version matches the running service. The replay report separates functional drift from operational drift such as cache use, trace events, and cost.

Local API documentation is available at `http://localhost:8009/docs`.
