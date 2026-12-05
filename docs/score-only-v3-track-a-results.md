# Reviewed score-only v3 Track A result (2026-12-05)

The user supplied `scd-tinyllama-1b-adapter-reviewed-score-only-v3-track-a.zip` after running the prepared Colab notebook. The archive passed ZIP integrity checks and was imported into `artifacts/scorer-qlora-v3-track-a/`. Its SHA-256 is `8f6793309bccda8b503c911c5962786459a84841b80f4dd98e8f086c48970be4`. The import manifest records the adapter file hash and a **do not deploy** decision.

The archive's `training_metrics.json` reports TinyLlama 1.1B QLoRA training on a Tesla T4: 67 distinct reviewed training examples, balanced to 108 training rows, eleven separate-idea validation examples, four epochs, 187.75 seconds, training loss 1.2767 and evaluation loss 0.8597. Validation parsed 11/11 responses, matched 1/11 scores exactly and produced three distinct scores. These are training-run metrics supplied in the archive, not independent evidence of scoring quality.

We evaluated the imported adapter locally against the same untouched, eleven-example human-reviewed test split and score-only prompt used for v2.1. Raw results are in `artifacts/scoreonly-v3-track-a-heldout.json`; the machine-readable comparison is `artifacts/scoreonly-v3-track-a-comparison.json`.

| Held-out measure | Base TinyLlama | V2.1 adapter | V3 Track A adapter |
| --- | ---: | ---: | ---: |
| Parseable scores | 0/11 | 11/11 | 11/11 |
| Exact score matches | n/a | 1/11 | 2/11 |
| Mean absolute error | n/a | 1.8182 | 2.0909 |
| Within one score point | n/a | 5/11 | 4/11 |
| Distinct predicted scores | 0 | 2 | 3 |

V3 predicted score 4 on nine of eleven cases. A constant score of 2 would have mean absolute error 1.4545 on these labels. V3 therefore has one extra exact match over v2.1, but worse overall error and worse within-one accuracy. It is **not approved for automatic scoring or deployment**. The eleven-case test is small; its result is enough to reject an improvement claim, not to establish precise population performance. Keep this held-out set unchanged for the next comparison.

The corrected, fresh Track A review was prepared separately as an 84-row v4 dataset with 73 training and eleven validation examples. Its self-contained Colab notebook is `jobs/finetune/colab_tinyllama_1b_v4_fresh_track_a.ipynb`. A v4 adapter archive has not yet been supplied; evaluate it on the same held-out split when it arrives. Track B source checks and independent verdicts are a separate gate for M11 threshold decisions; threshold 70 remains deployed.
