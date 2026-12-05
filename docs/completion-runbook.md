# Idea Validator completion runbook

Follow the phases in order from PowerShell opened in the repository root. Do not mark
human work, model results, or cluster evidence complete until it has actually happened.

## 1. Install and verify prerequisites

1. Install Git, Python 3.12 or newer, Node.js, Docker Desktop, `kubectl`, and Minikube.
2. Start Docker Desktop and wait until its engine reports that it is running.
3. Verify the tools:

```powershell
git --version
py --version
node --version
docker version
docker compose version
kubectl version --client
minikube version
```

Official setup references:

- Docker Desktop for Windows: https://docs.docker.com/desktop/setup/install/windows-install/
- Kubernetes tools: https://kubernetes.io/docs/tasks/tools/
- `kubectl` on Windows: https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/

## 2. Prepare the local environment

1. Create the virtual environment if it does not exist:

```powershell
py -m venv .venv
```

2. Install development dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r services\api\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r services\tool_layer\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services\scouts\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services\kb\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r services\orchestrator\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r services\scorer\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r services\agenticops\requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -r services\critic\requirements-dev.txt
```

3. Run the complete verification script:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_project.ps1
```

Expected result: every test group passes, Ruff passes, JavaScript parses, Compose
resolves, Kubernetes renders, and the last line says `All project checks passed.`

## 3. Configure secrets without committing them

1. Copy the environment template:

```powershell
Copy-Item .env.example .env
```

2. Generate local secrets:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

3. Put the first value in `.env` as `JWT_SECRET` and the second as
   `ARTIFACT_ENCRYPTION_KEY`. Set a separate random `AGENTICOPS_TOKEN`.
4. Only if collecting Reddit as an additional source, create a Reddit OAuth application at `https://www.reddit.com/prefs/apps`. Use a
   confidential application type that supplies a client ID and secret. Put the values
   in `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`. Set `SOURCE_USER_AGENT` to the
   descriptive format already shown in `.env.example`, including your Reddit username.
5. If the team elects to collect GitHub as one source, create a short-lived,
   least-privilege token under GitHub Settings > Developer settings > Personal access
   tokens, then set `GITHUB_TOKEN`. The official instructions are at
   https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens.
6. Never paste secrets into screenshots, Markdown, source files, or Git history.

## 4. Start the complete local platform

```powershell
docker compose up -d --build postgres redis tool-layer kb analyst scorer verdict validators critic agenticops orchestrator api ui
docker compose ps
```

Check every service:

```powershell
$ports = 8000..8010
foreach ($port in $ports) {
  try {
    $health = Invoke-RestMethod "http://localhost:$port/health"
    Write-Host "$port $($health.status) $($health.service)"
  } catch {
    Write-Host "$port not configured or not healthy"
  }
}
```

Open `http://localhost:3000` and confirm the header says `API online`. Exercise:

1. Profile: register, log in, save skills and constraints.
2. Validate: submit the sample and inspect gates, scores, confidence, and stability.
3. Challenge: challenge an evidence claim and record the Critic response.
4. What-if: create version 2 and verify history retains version 1.
5. Discover: submit interests and approve any budget pause.
6. History and compare: select exactly two ideas and compare all six dimensions.

## 5. Complete the 1,500-card, three-source corpus

The local snapshot already has 1,555 cards from Hacker News (602), DEV (499), and
Software Engineering Stack Exchange (454). The required corpus size and source count
are met. The collectors can refresh it; Knowledge Base ingestion deduplicates stable
source IDs.

1. Collect Hacker News cards:

```powershell
docker compose --profile jobs run --rm scout-hn scouts.hackernews --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --limit 500
```

2. Refresh DEV and Software Engineering Stack Exchange through their public APIs:

```powershell
docker compose --profile jobs run --rm scout-devto scouts.devto --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --tag showdev --limit 100 --pages 5
docker compose --profile jobs run --rm scout-stackexchange scouts.stackexchange --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --site softwareengineering --limit 100 --pages 5
```

3. Collect GitHub only when you are ready to do the GitHub-related source work:

```powershell
docker compose --profile jobs run --rm scout-github scouts.github --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --limit 100 --pages 10 --query "created:>=2025-01-01 stars:>=5 archived:false language:Python"
docker compose --profile jobs run --rm scout-github scouts.github --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --limit 100 --pages 10 --query "created:>=2025-01-01 stars:>=5 archived:false language:JavaScript"
```

4. Collect Reddit as an optional fourth or fifth source with several problem-oriented queries:

```powershell
docker compose --profile jobs run --rm scout-reddit scouts.reddit --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --limit 100 --pages 10 --query "need app OR wish there was"
docker compose --profile jobs run --rm scout-reddit scouts.reddit --tool-layer http://tool-layer:8001 --ingest-url http://kb:8002 --limit 100 --pages 10 --query "alternative to OR frustrated with"
```

5. Check coverage after every batch:

```powershell
Invoke-RestMethod http://localhost:8002/coverage | ConvertTo-Json -Depth 5
.\.venv\Scripts\python.exe -m scripts.completion_status
```

Stop only when coverage reports at least 1,500 cards and at least three source keys.

For the existing local SQLite corpus, preserve the full public card text and a checksum
before switching databases or machines:

```powershell
.\.venv\Scripts\python.exe -m scripts.kb_snapshot export data\kb.db data\cards-snapshot.jsonl
```

After starting a new Knowledge Base, restore the snapshot with

```powershell
.\.venv\Scripts\python.exe -m scripts.kb_snapshot restore data\cards-snapshot.jsonl --kb-url http://localhost:8002
```

When the Knowledge Base runs on PostgreSQL, export its full card records through
the API before changing clusters:

```powershell
.\.venv\Scripts\python.exe -m scripts.kb_snapshot export-url eval\data\cards-snapshot.jsonl --kb-url http://localhost:8002
```

The restore is repeatable. Check `/coverage` afterward. The public snapshot and
manifest in `eval/data/` are included in the repository; the local `data/` folder
is ignored by Git. Export the snapshot again after collecting new sources.
Respect provider rate limits and terms; do not bypass access controls or scrape HTML.

6. The supplied two-member review retained all 20 query-niche labels. The accepted
   niche-tag baseline on the 1,555-card corpus is hit-rate@5 0.60 and MRR 0.435.
   Strict human relevance is hit-rate@5 0.20, MRR 0.15 and precision@5 0.06;
   report these separately. To rerun the niche-tag evaluation:

```powershell
.\.venv\Scripts\python.exe eval\run_retrieval_eval.py --kb-url http://localhost:8002 --queries eval\retrieval_queries.corrected.json --output eval\results\retrieval-1555-reviewed-niche.json --baseline eval\retrieval_baseline.json
```

The original 67-card pilot baseline is archived under `eval/results/`. Run
`python -m eval.validate_human_review eval` to verify the imported relevance
labels against the captured top-five search responses.

## 6. Review at least 60 scorer examples

This phase must be performed by people. Do not bulk-change `human_checked` with a text
editor.

1. List the review queue in review order:

```powershell
Get-Content jobs\finetune\datasets\review-queue.jsonl |
  ForEach-Object { $_ | ConvertFrom-Json } |
  Sort-Object review_order |
  Select-Object review_order,example_id,dimension,score,reason
```

2. Split the queue between both members, for example odd and even `review_order`.
3. For each record, read the idea, supplied evidence, current score, rubric, and reason.
   Correct the score and reason if required. Each reviewer runs:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.review_dataset jobs\finetune\datasets\review-queue.jsonl EXAMPLE_ID --reviewer "Member Name" --score 3 --reason "Specific evidence-based reason"
```

4. Ensure the reviewed scores collectively include rounded levels 0, 1, 2, 3, 4, and
   5. Do not force a level when the evidence does not justify it; review more examples
   instead.
5. Merge signed reviews into the master dataset:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.merge_reviews jobs\finetune\datasets\drafts.jsonl jobs\finetune\datasets\review-queue.jsonl jobs\finetune\datasets\reviewed.jsonl
```

6. Run the hard readiness gate:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.validate_dataset jobs\finetune\datasets\reviewed.jsonl --tuning-ideas jobs\finetune\datasets\tuning_idea_ids.json
```

The output must say `ready: true`, at least 300 examples, and at least 60 reviewed.

7. Create leakage-safe train and test files:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.split_dataset jobs\finetune\datasets\reviewed.jsonl jobs\finetune\datasets\split
```

## 7. Build the independent human verdict evaluation set

The separate twelve-case Track B verdict holdout has now been reviewed and
evaluated on inputs locked before the human verdicts were opened. Thresholds
70 and 80 both agreed on 2/12 cases with zero false GO calls, so the deployed
threshold remains 70. See `docs/track-b-verdict-results-2026-12-05.md`.
No further scorer training is planned.

The supplied package has already populated 12 reviewed cases. M11 agreed on 7/12
with zero false GO decisions. Its evidence statements are synthetic evaluation
fixtures. A separate source-backed set under `eval/real_evidence/` now contains
five cases with 17 public sources and all four verdict classes. M11 agreed on
3/5 at the deployed `T_go=70`; an isolated 80-threshold candidate scored 5/5
on those same cases, but remains undeployed pending a real holdout. Keep the
following procedure for constructing new independent cases. The two added cases
and GO/PIVOT analysis are in
`eval/real_evidence/candidate_cases.md` and
`eval/real_evidence/verdict-disagreement-analysis.md`.

1. Copy the valid six-dimension template:

```powershell
Copy-Item eval\verdict_cases.template.json eval\verdict_cases.json
```

2. Duplicate the object in the JSON list for each independent idea. Give every case a
   unique `case_id`. Replace all placeholder text, evidence IDs, gates, profile values,
   and scores. Do not reuse scorer training ideas.
3. Each member independently chooses a verdict before looking at the M11 result.
4. Record the agreed human label through the audited CLI:

```powershell
.\.venv\Scripts\python.exe -m eval.label_verdict_case eval\verdict_cases.json CASE_ID --reviewer "Member Name" --verdict PIVOT --notes "Reason for the independent human decision"
```

5. Start the verdict service if it is not already running:

```powershell
docker compose up -d verdict
```

6. Generate the confusion matrix:

```powershell
.\.venv\Scripts\python.exe -m eval.run_verdict_eval eval\verdict_cases.json eval\results\verdict-evaluation.json --verdict-url http://localhost:8007
```

7. Record total cases, agreement, false GO count, the confusion matrix, disagreements,
   and any threshold change. If thresholds change, version `config/verdict.yaml`
   and update the runtime values in `k8s/base/configmap.yaml` (or local `.env`),
   restart API and Verdict Engine, run the evaluation again, and report
   before-and-after results rather than overwriting the original evidence.

## 8. Train and evaluate the QLoRA adapter

TinyLlama v1, v2, v2.1, v3 and v4 QLoRA experiments were trained on a Colab T4
and measured locally. V4 score-only improved the fixed eleven-case held-out
mean absolute error to 1.0909, with 4/11 exact matches; it remains experimental
and is not a full scorer-service adapter. See
`docs/score-only-v4-fresh-track-a-results.md`. The v1 base/adapter and hosted Gemini 3.5 Flash-Lite were
compared on the same 11 human-reviewed held-out cases with a compact v1 prompt.
`artifacts/evaluation.json` contains the merged three-model results. The
hosted model had MAE 0.8182 and 11/11 valid JSON, but only 4/11 responses cited
allowed evidence IDs. The v1 adapter had MAE 2.4625 on eight parsed cases.
Neither is approved as an unguarded scoring service. Full training settings
and the reviewed-only v2.1 result are in
`docs/training-score-only-plan-2026-12-05.md` and the final report.
The scorer has the M10 local retry, hosted Gemini fallback and deterministic
rule fallback path with schema, rubric and evidence-ID validation. Hosted
fallback is disabled by default. The current adapters remain unsuitable for
automatic scoring; keep `FINE_TUNED_MODEL_URL` unset. See
`docs/hosted-model-comparison.md` for the opt-in configuration.

To reproduce the hosted comparison, with `GEMINI_API_KEY` in ignored `.env`:

```powershell
.\.venv\Scripts\python.exe -m jobs.finetune.evaluate_hosted_gemini jobs\finetune\datasets\split\test.jsonl artifacts\hosted-gemini-heldout.json
.\.venv\Scripts\python.exe -m jobs.finetune.merge_three_model_comparison jobs\finetune\datasets\split\test.jsonl artifacts\evaluation-base-vs-finetuned.json artifacts\hosted-gemini-heldout.json artifacts\evaluation.json
```

Verify the account tier and actual charge in AI Studio before claiming zero
billed cost. The report includes one reviewed example where fine-tuning did not
help. Do not start the model-server profile with the current adapters.

## 9. Deploy and prove Kubernetes behavior

1. Start the cluster and enable required addons:

```powershell
minikube start --cpus 6 --memory 12288
minikube addons enable ingress
minikube addons enable metrics-server
kubectl cluster-info
```

2. Point Docker at Minikube for this PowerShell session:

```powershell
minikube -p minikube docker-env --shell powershell | Invoke-Expression
```

3. Build every local image referenced by the manifests:

```powershell
docker build -t idea-validator/api:dev services\api
docker build -t idea-validator/ui:dev services\ui
docker build -t idea-validator/tool-layer:dev services\tool_layer
docker build -t idea-validator/kb:dev services\kb
docker build -t idea-validator/analyst:dev services\analyst
docker build -t idea-validator/orchestrator:dev services\orchestrator
docker build -t idea-validator/validators:dev services\validators
docker build -t idea-validator/scorer:dev -f services\scorer\Dockerfile .
docker build -t idea-validator/verdict:dev -f services\verdict\Dockerfile .
docker build -t idea-validator/agenticops:dev services\agenticops
docker build -t idea-validator/critic:dev services\critic
docker build -t idea-validator/scouts:dev services\scouts
docker build -t idea-validator/evaluation:dev -f jobs\evaluation\Dockerfile .
```

4. Create a local secret file. It is ignored by Git:

```powershell
Copy-Item k8s\platform-secrets.example.yaml k8s\platform-secrets.yaml
```

Replace every `replace-me` value. Ensure the username and password embedded in
`DATABASE_URL` exactly match `POSTGRES_USER` and `POSTGRES_PASSWORD`.

5. Deploy:

```powershell
kubectl apply -f k8s\base\namespace.yaml
kubectl apply -f k8s\platform-secrets.yaml
kubectl apply -k k8s\base
kubectl -n idea-validator get pods,deploy,statefulset,job,cronjob,hpa,ingress,pvc
kubectl -n idea-validator wait --for=condition=Available deployment --all --timeout=10m
```

6. Test persistence. Create a profile or idea, record its ID, restart the API and data
   pods one at a time, wait for readiness, and verify the same record remains. Capture
   PVC output and the before/after UI as `docs/evidence/persistence.png`.
7. Test HPA:

```powershell
kubectl -n idea-validator get hpa -w
kubectl -n idea-validator top pods
```

Generate validation traffic from a temporary in-cluster pod, wait for the desired
replica count to change, and capture `docs/evidence/hpa.png`.
8. Test NetworkPolicy from an ordinary pod and from the Tool Layer pod. Save blocked and
   allowed command output to `docs/evidence/network-policy.txt`.
9. Prove rollout and rollback:

```powershell
kubectl -n idea-validator rollout restart deployment/api
kubectl -n idea-validator rollout status deployment/api
kubectl -n idea-validator rollout history deployment/api
kubectl -n idea-validator rollout undo deployment/api
kubectl -n idea-validator rollout status deployment/api
```

Capture the healthy rollout and rollback as `rollout.png` and `rollback.png`.
10. Run and save the evaluation Job logs:

```powershell
kubectl -n idea-validator delete job platform-evaluation --ignore-not-found
kubectl apply -f k8s\base\evaluation-job.yaml
kubectl -n idea-validator wait --for=condition=Complete job/platform-evaluation --timeout=10m
kubectl -n idea-validator logs job/platform-evaluation | Tee-Object docs\evidence\evaluation-job.log
```

11. Open the AgenticOps dashboard and capture `docs/evidence/dashboard.png` with visible
    runs, metrics, and alerts.

### Run Jenkins against the test cluster

Use a Linux multibranch Jenkins agent with Python, Git, Docker and kubectl. Set
`IMAGE_REGISTRY` to the registry host and project path. Configure the agent's Docker
credential store with push access and give the test cluster pull access. Add the
project test kubeconfig to Jenkins as a secret file named
`idea-validator-test-kubeconfig`. Its identity needs workload deployment, rollout,
Job log and API service proxy access. Provision the project namespace and secrets,
then populate the test KB before evaluating retrieval.

Run the main branch job and inspect its readiness check. The scheduled main build
runs the evaluation Job and archives `artifacts/jenkins/evaluation.log`, including
the hit rate, reciprocal rank and baseline comparison. Capture real successful
and failed runs for the report.

## 10. Complete repository and GitHub work

These are intentionally left for the team.

1. Review `git status` and ensure `.env`, Kubernetes secrets, model artifacts, and local
   databases are not staged.
2. Create a remote repository and add it as `origin`.
3. Create a feature branch; do not work directly on the protected default branch.
4. Commit coherent changes with descriptive messages and push the branch.
5. Enable branch protection: require pull requests, at least one approval, and required
   CI checks from `.github/workflows/pr-checks.yml`.
6. Open a pull request. The second member reviews code and AI-assisted changes, requests
   or makes corrections, and approves only after checks pass.
7. Capture one green workflow, one intentionally failing workflow followed by the fix,
   the pull request approval, and the protected branch settings.
8. Fill `docs/contribution-table.md` from actual commits and reviews. Update
   `docs/ai-usage-log.md` with reviewer names and corrections.

## 11. Finish the report and submission package

1. Replace every pending value in `docs/final-report-draft.md` and the report DOCX with:
   final corpus counts, retrieval metrics, reviewed-example counts, verdict confusion
   matrices, tuned thresholds, GPU/training configuration, three-model comparison,
   costs, latency, cluster measurements, and one failure case.
2. Insert only final-environment screenshots and add captions explaining what each proves.
3. Keep the report at ten pages or fewer as required by the project guide.
4. Save the finished report as `docs/Idea_Validator_Final_Report.docx`.
5. Render it for visual inspection:

```powershell
.\.venv\Scripts\python.exe scripts\render_docx_windows.py docs\Idea_Validator_Final_Report.docx docs\.qa_final_report
```

Inspect every `page-N.png` for clipping, orphaned headings, unreadable tables, blank
pages, and placeholder text.
6. Export the reviewed report as `docs/Idea_Validator_Final_Report.pdf` and open it to check pagination and captions. Submit the PDF through GCR with the repository link, captioned screenshots, AI log and contribution table signed by both members.
7. Run final verification:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_project.ps1
.\.venv\Scripts\python.exe -m scripts.completion_status
git status
```

The status command must show every objective project gate as `PASS`. GitHub checks,
peer review, contribution percentages, and submission portal upload still require both
team members to confirm them manually.
