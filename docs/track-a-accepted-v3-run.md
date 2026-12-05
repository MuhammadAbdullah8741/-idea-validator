# Track A accepted data and v3 run status (2026-12-05)

The user explicitly confirmed that the second Track A ZIP contains corrected
human reviews and instructed us to accept it for project work. The source ZIP
and its checksum are preserved in
`outputs/human-review-next/submitted-track-A-v2/`. The historical comparison
with the preceding draft remains in `provenance-comparison.md`; it does not
block this user-authorized import.

`python -m jobs.finetune.import_track_a_consensus` imported 29 numeric
consensus rows from the six ideas and recorded seven abstentions separately.
Fourteen numeric disagreements were resolved by the submitted consensus.
The imported labels are in
`jobs/finetune/datasets/reviewed-track-A-consensus.jsonl`. The v3 training
input combines them with the existing 49 reviewed pre-test rows in
`jobs/finetune/datasets/reviewed-scoreonly-v3-train.jsonl`. No held-out test
idea was added. The machine-readable manifest is
`outputs/human-review-next/track-A-import-manifest.json`.

Validation: 78/78 records reviewed, 33 idea groups, no schema errors. The
fixed prior validation group has 11 rows; the v3 training group has 67 unique
rows across 29 ideas. Class-balanced training uses 108 rows, 18 per integer
score 0–5, so every unique training row appears at least once. The longest
prompt plus answer is 789 tokens against the 1024-token limit. The bundled
Colab notebook passed ZIP checksum and held-out-test isolation checks:
`jobs/finetune/colab_tinyllama_1b_v3_track_a.ipynb`.

The user subsequently supplied the trained v3 adapter ZIP. It passed archive
integrity and import checks, and local CPU evaluation completed against the
untouched eleven-case held-out split. V3 parsed 11/11 answers, matched 2/11
scores exactly, and had mean absolute error 2.0909. It is not approved for
automatic scoring. See `docs/score-only-v3-track-a-results.md` for the full
comparison and archive provenance.

## M11 GO threshold comparison run

`eval/results/verdict-threshold-70-vs-80-track-A-accepted.json` contains the
full before/after confusion matrices and row-level predictions. The deployed
threshold remains 70; the run changed it in process only.

| Set | GO threshold | Agreement | False GO | Human NO-GO called GO |
| --- | ---: | ---: | ---: | ---: |
| Five real-source cases | 70 | 3/5 | 2 | 0 |
| Five real-source cases | 80 | 5/5 | 0 | 0 |
| Twelve synthetic behavior fixtures | 70 | 7/12 | 0 | 0 |
| Twelve synthetic behavior fixtures | 80 | 7/12 | 0 | 0 |

On the five real-source cases, the two human PIVOT cases with M11 scores 77
and 75 change from GO at 70 to PIVOT at 80; the GO, NO-GO and insufficient
cases do not change. These five cases were previously used to choose 80, so
this is a replay, not an independent threshold validation. Track B's twelve
separate holdout cases are still being prepared by the team. The final
decision on changing the deployed threshold waits for their independent
human verdicts and the before/after holdout matrices.

Confusion matrices for the five real-source cases (rows: human verdict;
columns: M11 verdict):

| Human verdict | 70: GO | 70: PIVOT | 70: NO-GO | 70: INSUFFICIENT | 80: GO | 80: PIVOT | 80: NO-GO | 80: INSUFFICIENT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GO | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| PIVOT | 2 | 0 | 0 | 0 | 0 | 2 | 0 | 0 |
| NO-GO | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 |

## Data limitations

The six Track A source forms still call the team profile assumed, and both
reviewers abstained on every learning dimension. The `scorer_02` risk
dimension also abstained. Those abstentions were not converted to numeric
labels. The v3 experiment can test whether the 29 additional consensus
scores improve the scorer, but it cannot establish learning-dimension quality
or that the provisional team profile is accurate.
