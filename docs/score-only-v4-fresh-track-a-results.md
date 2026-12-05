# Fresh Track A score-only v4 result (2026-12-05)

The user supplied `scd-tinyllama-1b-adapter-reviewed-score-only-v4-fresh-track-a.zip` from the prepared Colab run. The archive passed ZIP integrity and adapter import checks. Its SHA-256 is `3b62542714dab66fe634882c83c339ad36cb65cfe1d024660431477f0209165f`; the imported adapter is at `artifacts/scorer-qlora-v4-fresh-track-a/`.

The archive reports TinyLlama 1.1B QLoRA training on 73 reviewed training examples, eleven separate-idea validation examples, four epochs and 194.24 seconds. Training loss was 1.2033 and evaluation loss 0.8801. Validation parsed 11/11 generated scores, matched 2/11 exactly and produced three distinct scores. These are metrics supplied with the Colab archive.

We evaluated the imported adapter locally with the same score-only prompt and untouched eleven human-reviewed held-out examples used for v2.1 and v3. The raw per-case record is `artifacts/scoreonly-v4-fresh-track-a-heldout.json`; the machine-readable comparison is `artifacts/scoreonly-v4-fresh-track-a-comparison.json`.

| Held-out measure | Base TinyLlama | V2.1 | V3 | V4 fresh Track A |
| --- | ---: | ---: | ---: | ---: |
| Parseable scores | 0/11 | 11/11 | 11/11 | 11/11 |
| Exact score matches | n/a | 1/11 | 2/11 | 4/11 |
| Mean absolute error | n/a | 1.8182 | 2.0909 | 1.0909 |
| Within one point | n/a | 5/11 | 4/11 | 8/11 |
| Distinct predicted scores | 0 | 2 | 3 | 4 |

V4 is the best of these adapters on this fixed test and beats the constant-score-2 baseline (mean absolute error 1.4545). It still misses seven exact scores out of eleven; one case has a four-point error. The small test and prior reuse of this set for comparisons limit the strength of any generalization claim. **Keep v4 experimental and do not enable automatic scoring** without a new independent human-reviewed holdout and an explicit acceptance rule. It produces a single score digit, not the full JSON and evidence-citation response required by the scorer service.

No M11 GO threshold change follows from this result. Track B source checks and independent verdict labels remain separate work; threshold 70 stays deployed.
