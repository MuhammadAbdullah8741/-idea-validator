# Review and threshold comparison for five source-backed verdicts

M11 uses `T_go=70`, `T_no=50`, and course-project weights that give feasibility
35% and learning 20%. All three cases pass the evidence, feasibility, risk, and
duplicate gates. The duplicate gate only forces NO-GO when a duplicate is named
and differentiation is **below 3**; all three cases have differentiation 3.

| Case | Human consensus | M11 | Score | Main issue to resolve |
|---|---|---|---:|---|
| CI Waste Lens | PIVOT | GO | 77 | The human label applies to the already narrowed GitHub Actions idea, with a further one-repository limit and explicit repeated-work focus. M11's course-project score gives less weight to competition. |
| Decision Ledger Lite | PIVOT | GO | 75 | The human label applies to the already narrowed local-first idea, with further no-recording-bot and no-auto-publish conditions. M11 considers the recorded feasibility and learning scores strong enough for GO. |
| Intent Friction | GO | GO | 82 | Agreement. The human note adds a local, no-telemetry constraint that should be explicit in the case description. |

The user confirmed that the two PIVOT labels apply to the **already narrowed**
ideas as submitted. The remaining scope conditions are recorded in the human
consensus notes. The GO/PIVOT outcomes are therefore genuine disagreements in
this evaluation. Raising `T_go` from 70 to 80 would separate the first three
scores, but selecting a threshold solely from three cases would overfit.

The engine now reads thresholds and the confidence floor from environment values;
the Kubernetes Verdict Engine and API both receive the `verdict-config` ConfigMap.
This enabled an isolated before/after comparison without changing deployment.
The deployed values remain unchanged.

The two candidates in `candidate_cases.md` received independent labels and were
added to the source-backed set. The original 3-case matrix is archived; the
five-case matrix is the before-tuning result. `eval.compare_verdict_thresholds`
tested `T_go=80` in an isolated process. It raised agreement from **3/5 to 5/5**
and reduced false GO from **2 to 0** on these same cases. The separate 12-case
synthetic behavioral suite stayed at **7/12** agreement with zero false GO.

| Human label / M11 result at 70 | GO | PIVOT | NO-GO | INSUFFICIENT EVIDENCE |
|---|---:|---:|---:|---:|
| GO | 1 | 0 | 0 | 0 |
| PIVOT | 2 | 0 | 0 | 0 |
| NO-GO | 0 | 0 | 1 | 0 |
| INSUFFICIENT EVIDENCE | 0 | 0 | 0 | 1 |

| Human label / M11 result at 80 | GO | PIVOT | NO-GO | INSUFFICIENT EVIDENCE |
|---|---:|---:|---:|---:|
| GO | 1 | 0 | 0 | 0 |
| PIVOT | 0 | 2 | 0 | 0 |
| NO-GO | 0 | 0 | 1 | 0 |
| INSUFFICIENT EVIDENCE | 0 | 0 | 0 | 1 |

The candidate was selected after inspecting these labels, so 5/5 is an
**in-sample fit**, not an unbiased estimate of future agreement. The real set has
one GO and one NO-GO. Keep the deployed `T_go=70` until a separate real holdout
tests whether 80 generalizes. The exact comparison and per-case outcomes are in
`eval/results/verdict-threshold-candidate-80.json`. Do not silently alter labels.
