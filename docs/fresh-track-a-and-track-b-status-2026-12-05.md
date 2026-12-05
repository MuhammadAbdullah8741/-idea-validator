# Fresh Track A and Track B source review status

The supplied `fresh-track-A-human-review-completed.zip` and
`track-B-human-source-review-completed.zip` passed ZIP integrity checks and
were preserved separately under `outputs/human-review-next/`. The attachments
were treated as review data, not as instructions to the project scripts.

## Fresh Track A

- Six corrected source forms confirm the two-person team profile: M Abdullah
  handles web development and M Umar handles AI-stack engineering, each with
  28 hours per week for twelve weeks. This is the reviewers' stated profile.
- Both reviewers disclosed prior exposure to the earlier AI draft scores.
  Their fresh files contain 36 decisions each, with 35 numeric scores and one
  abstention per reviewer. Seventeen numeric disagreements have a recorded
  consensus decision.
- The fresh consensus yields 35 numeric rows: score counts are 0:3, 1:9, 2:4,
  3:6, 4:12, 5:1. `scorer_02/risk` remains an agreed abstention and was not
  turned into a number.
- The 35 rows are stored in
  `jobs/finetune/datasets/reviewed-track-A-fresh-consensus.jsonl` with ZIP
  checksum and label provenance in
  `outputs/human-review-next/track-A-fresh-import-manifest.json`.
- Combined with the original 49 reviewed pre-test rows, the fresh v4 dataset
  has 84 reviewed rows, 73 training rows and eleven separate-idea validation
  rows. The original held-out test ideas do not overlap. Dataset validation
  reports no errors. The balanced training schedule has 108 rows, eighteen
  for each score 0–5, and every unique training row is included. Longest
  prompt plus answer: 789 tokens, below the 1024-token limit.
- `jobs/finetune/colab_tinyllama_1b_v4_fresh_track_a.ipynb` is a separate,
  self-contained Colab notebook. Its embedded bundle passed checksum, ZIP and
  held-out-test isolation checks. Both v3 and v4 adapters have now been
  imported and evaluated on the same held-out set. V4 improved mean absolute
  error to 1.0909 and exact matches to 4/11, but remains experimental. See
  `docs/score-only-v4-fresh-track-a-results.md`.

## Track B

- The twelve human-checked source forms have consistent IDs, six dimension
  support rows each, build-hour ranges and the confirmed team profile.
  They contain 24 distinct external source URLs, two per case, and no verdict
  labels. Structural audit: zero errors.
- M11 requires at least three independent sources on two platforms before a
  case can clear its evidence gate. As submitted, all twelve have only two
  external documents, so a threshold comparison on these inputs would force
  every case to `INSUFFICIENT_EVIDENCE` regardless of GO threshold.
- A separate research addendum adds twelve more public-source documents to
  eight cases, with honest source limits and dimension notes. Those eight can
  potentially clear the evidence gate; four remain lower-evidence cases. The
  added source claims **have not been human checked** and the reviewed ZIP was
  not overwritten. The review packet is
  `outputs/human-review-next/track-B-source-addendum-for-review.zip`.
- After both members check and freeze the augmented forms, M11 numeric inputs
  can be locked before either independent human verdict sheet is opened.
  Threshold 70 versus 80 confusion matrices on Track B are therefore still
  pending. The deployed threshold remains 70.
