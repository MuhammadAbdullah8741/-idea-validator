# Reviewed-only score-focused experiment (v2.1)

The v2 adapter produced valid JSON but returned score 1.0 on every reviewed
held-out example. A follow-up review of 36 old card-derived cases yielded 26
abstentions and ten self-duplicate score-zero cases, so those records do not
provide a varied new training set. This experiment therefore uses only the
existing 49 human-reviewed examples from the original pre-test training split.

- 38 unique training examples from 23 idea groups, balanced to 48 rows (eight
  per integer score 0 through 5).
- 11 validation examples from four separate idea groups. All six dimensions
  and score levels 0 through 5 remain represented in training.
- The original 60-example test split is untouched; 11 of those examples have
  human-reviewed labels for the final local comparison.
- Each completion contains only one score digit and the end-of-sequence token.
  Rubric anchors and four compact evidence cards are in the prompt.
- The Colab T4 run uses TinyLlama 1.1B QLoRA, up to six epochs, validation each
  epoch, best-checkpoint selection by validation loss, and early stopping.
  Validation predictions are also saved so constant-score behavior is visible.

Local preflight measured at most 789 prompt-plus-answer tokens against a
1024-token limit. TRL masked 593 prompt tokens and left only two score-answer
tokens trainable in a sample. The self-contained notebook's embedded bundle
passed checksum and ZIP checks and contains exactly 49 reviewed records, with no
held-out test file. On the same score-only prompt, the untrained base model
produced no parseable score in 11/11 reviewed held-out cases.

The notebook is `jobs/finetune/colab_tinyllama_1b_v2_scoreonly.ipynb`. The
training run completed on a Colab Tesla T4 in 147.1 seconds over six epochs
and 72 optimizer steps. The returned archive passed ZIP integrity checks, its
TinyLlama base-model reference matched, and the imported adapter passed a local
CPU forward pass.

Validation generation returned 11/11 parseable scores and four distinct values,
but exact accuracy was 2/11 and mean absolute error was 2.0. The independent
held-out comparison on 11 human-reviewed test examples produced:

| Metric | Base model | Score-only adapter |
| --- | ---: | ---: |
| Parsed scores | 0/11 | 11/11 |
| Exact score accuracy | 0/11 | 1/11 |
| Mean absolute error on parsed scores | n/a | 1.8182 |
| Within one point on parsed scores | n/a | 5/11 |
| Distinct predicted scores | 0 | 2 (`1` and `4`) |
| Mean CPU latency per example | 9.73 s | 8.57 s |

Eight of the eleven adapter predictions were `1`; three were `4`. A constant
score-1 baseline on the same gold labels has mean absolute error 1.5455, so the
score-focused adapter did not improve score quality even though it learned to
return a digit. The adapter is **not approved for automatic scoring**. It also
does not produce the full JSON/citation schema, so it cannot directly replace
the model server even if score accuracy improved. The small unique training set
is a substantial limitation. Further QLoRA runs on these same labels are not
justified by this result.

Machine-readable records: `artifacts/scoreonly-base-heldout.json`,
`artifacts/scoreonly-v2-1-heldout.json`, and
`artifacts/scorer-qlora-v2-scoreonly/training_metrics.json`.
