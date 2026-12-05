# Track B independent verdict holdout result (2026-12-05)

The submitted `track-B-verdicts-completed.zip` passed ZIP integrity. SHA-256: `aa96802a363c83735ce49c7160c7a66c7437116b0fac0c7eca51448f6055e3ba`. The two files identify M Abdullah and M Umar as reviewers and state that they did not view M11 predictions. The files themselves cannot independently prove reviewer identity or review timing. All twelve case IDs have a verdict, reason, source IDs and reviewer confirmation; cited IDs match the frozen forms. The sheets disagree on six cases; all six appear in the separately submitted consensus, and the other six consensus labels match both sheets. Consensus counts: GO 3, PIVOT 4, NO-GO 3, INSUFFICIENT_EVIDENCE 2.

Before these human verdicts were opened, `eval/track_b_inputs_locked.json` held twelve M11 inputs with SHA-256 `2e78f538964e8200fa6ed6c664b7d642d4247b8fbf1d0654e049dc77aa5bd645`. These were generated from the corrected source forms using the deployed deterministic scorer fallback and explicit conservative features, **not** v4. Unsupported dimensions received zero score and confidence. This choice exposes the current service behavior and limits the conclusions: low confidence and missing local evidence dominate several decisions. The original source forms and two independent verdict files remain archived under `outputs/human-review-next/`.

Using those identical locked inputs, M11 agreed with consensus on **2/12** cases at both deployed GO threshold 70 and candidate threshold 80. Both settings made zero false GO decisions and zero human NO-GO-to-GO errors. No case changed verdict between 70 and 80. Raw row-level predictions and matrices are in `eval/results/track-b-threshold-70-vs-80.json`.

Confusion matrices below use human consensus as rows and M11 prediction as columns. Each cell is `GO / PIVOT / NO-GO / INSUFFICIENT_EVIDENCE`.

| Human consensus | GO threshold 70 | GO threshold 80 |
| --- | --- | --- |
| GO | 0 / 2 / 0 / 1 | 0 / 2 / 0 / 1 |
| PIVOT | 0 / 0 / 0 / 4 | 0 / 0 / 0 / 4 |
| NO-GO | 0 / 2 / 0 / 1 | 0 / 2 / 0 / 1 |
| INSUFFICIENT_EVIDENCE | 0 / 0 / 0 / 2 | 0 / 0 / 0 / 2 |

The earlier five source-backed cases gave 3/5 agreement at 70 and 5/5 at 80, but those five were used to select the candidate. This independent Track B holdout does **not** support changing the deployed GO threshold: 80 brings no gain. Keep `T_go=70`. The immediate failure mode is the fallback's limited evidence-sensitive scoring and abstention pattern, not GO threshold calibration. Report this honestly as a known limit; do not claim a successful threshold tune or automatic scorer readiness. No further training is planned at the user's direction.
