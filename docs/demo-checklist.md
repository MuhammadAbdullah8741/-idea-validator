# Submission Demonstration Checklist

Capture every screenshot from the final environment and add a one-line caption explaining what it proves. Do not use development placeholders as final evidence.

## Product

- [x] Sign up, log in and save a profile.
- [x] Discover results with evidence-backed ideas and agent trace.
- [x] Approval prompt for a deep search that exceeds budget.
- [x] A completed verdict card with gates, six scores, confidence and stability.
- [x] An INSUFFICIENT EVIDENCE result that explains what is missing.
- [x] A Challenge result from M12.
- [x] A what-if result showing version 2.
- [x] History and comparison of two ideas.

## Knowledge and model

- [x] Retrieval result with stable card and chunk IDs.
- [x] Coverage showing at least 1,500 cards across at least three official sources.
- [x] Fine-tuning comparison table for base, fine-tuned and hosted models.
- [x] One reviewed case where fine-tuning did not help.
- [x] Before and after verdict confusion matrices.

## AgenticOps

- [x] Full trace for one run.
- [x] Dashboard showing cost, latency, cache hits, retries and alerts.
- [x] Drift report after ingestion.
- [x] Controlled replay report showing no functional drift or explaining detected drift.

## Platform

- [x] All Kubernetes pods ready.
- [x] Resource measurements from `kubectl top pods`.
- [x] Rolling update and successful rollback.
- [x] NetworkPolicy test: external access fails outside M5 and succeeds inside M5.
- [ ] Green and intentionally failing Jenkins runs.

## GitHub items reserved for the team

- [ ] Protected main branch.
- [ ] Pull request with required checks and peer review.
- [ ] Intentional merge-conflict pull request and resolution.
- [ ] Green and intentionally failing GitHub Actions runs.
