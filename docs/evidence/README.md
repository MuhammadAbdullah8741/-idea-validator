# Final evidence folder

Put evidence captured from the final Kubernetes environment here. Use these exact
filenames so `python -m scripts.completion_status` can verify that the set is complete.

- `dashboard.png` - AgenticOps dashboard with runs, latency, cost, retries, and alerts.
- `evaluation-job.log` - successful Kubernetes evaluation Job output.
- `hpa.png` - HPA output showing current and desired replicas.
- `network-policy.txt` - blocked and allowed connectivity test output.
- `persistence.png` - database and Redis PVCs plus proof that data survived restart.
- `rollout.png` - successful deployment rollout.
- `rollback.png` - rollback command and restored healthy revision.

Screenshots must come from the final environment. Do not copy development placeholders
into this folder merely to satisfy the filename check.

The updated Minikube deployment was smoke tested on 5 December 2026. The
`dashboard.png` capture shows the new scorer-fallback counter and live traces.
`cluster-status.txt` includes updated deployment readiness, measured pod
resources, and a Discover run that progressed from running to completed.
The local Minikube run also has command transcripts in
`cluster-status.txt`, `hpa.txt`, `persistence.txt`, and `rollout-rollback.txt`.
They document observed behavior but do not replace the four required screenshots.

## Product interface captures

These screenshots were captured from the deployed Minikube UI and API on 5 December 2026.

- `interface-profile.png` — account registration and saved build profile.
- `interface-verdict.png` — evidence-backed PIVOT with score, gates, confidence, stability and citations.
- `interface-challenge.png` — M12 challenge response on a scored dimension.
- `interface-whatif.png` — changed build estimate rescored as verdict version 2.
- `interface-discover.png` — completed Discover run with agent trace and ideas.
- `interface-approval.png` — low budget pauses deep search for approval.
- `interface-declined.png` — declining that approval stops the run.
- `interface-insufficient.png` — an unsupported idea returns insufficient evidence.
- `interface-history-compare.png` — saved validation history and comparison.

The updated coverage and verdict drift report is
`../../eval/results/drift-minikube-2026-12-05.json`: 1,814 cards from four
sources, 16 observed verdicts and no alert against the fixed 1,555-card
snapshot. That snapshot had no verdict distribution, so it cannot support a
verdict-shift comparison. The controlled encrypted run replay is
`../../eval/results/replay-minikube-2026-12-05.json`; both functional and
operational hashes matched in Minikube. A separate Docker Compose replay is
`../../eval/results/replay-compose-2026-12-05.json`.

`kb-coverage.json` is the live Minikube Knowledge Base response (1,814 cards,
four sources). `kb-retrieval-top5.json` records the top five cards for one
student study-group query, including stable card and chunk IDs, source URLs,
quotes and rank scores.
