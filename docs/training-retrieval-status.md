# Training and retrieval status — 2026-12-04

## Scorer training

- Dataset validation: 300 examples, 60 explicitly reviewed, no validation errors.
- Grouped split by idea: 240 train, 60 test.
- Local GPU: Intel Iris Xe only. QLoRA training ran on a Colab T4 and its final adapter was imported into `artifacts/scorer-qlora`.
- `train_qlora.py` now fails early without CUDA and selects BF16 or FP16 based on device support.
- The training default is TinyLlama-1.1B-Chat-v1.0, matching the assignment's 1B to 3B model requirement. The earlier 7B default was outside that range.
- Colab run: TinyLlama 1.1B, 2 epochs, 60 optimizer steps, 479.8 seconds, final train loss 0.9450. The archive passed ZIP integrity checks; the adapter base-model reference matches TinyLlama 1.1B. A local CPU forward pass loaded the adapter successfully.
- The first adapter's 11-case held-out CPU evaluation produced 8/11 parsed JSON scores, 4/11 valid evidence-ID sets, and mean absolute error 2.4625 among parsed scores.
- A completion-only v2 adapter was trained on a Colab T4 and imported to `artifacts/scorer-qlora-v2`. All 11 reviewed held-out cases returned valid JSON and citations, but every score was `1.0`; it is not ready for automatic scoring. See `docs/training-evaluation-v2-2026-12-04.md`.
- A reviewed-only score-focused v2.1 adapter was trained on a Colab T4 and imported to `artifacts/scorer-qlora-v2-scoreonly`. It parsed all 11 held-out scores, but matched only 1/11 labels with MAE 1.8182; it remains unapproved. See `docs/training-score-only-plan-2026-12-05.md`.
- A fresh Track A v4 score-only adapter was also trained and imported. On the same eleven human-reviewed held-out examples it parsed 11/11, matched 4/11 exactly and had MAE 1.0909, improving on v2.1 and v3. It remains experimental and does not produce the full service response. See `docs/score-only-v4-fresh-track-a-results.md`.
- The three-model held-out comparison is complete in `artifacts/evaluation.json`. Gemini 3.5 Flash-Lite scored 11/11 with MAE 0.8182 and mean latency 9.74 seconds; only 4/11 responses cited allowed evidence IDs. The free-tier cost is zero only if the account tier is confirmed; the published paid-rate estimate for all 11 calls is $0.004617. See `docs/hosted-model-comparison.md`. Training loss alone does not establish improved scoring quality.

## Retrieval

- Corpus: 1,555 cards from three sources; 20 reviewed queries.
- Previous `hybrid-hash-v1` niche-tag hit rate at five: 0.60. Independent human relevance review: hit rate 0.20, MRR 0.15, precision at five 0.06.
- Deployed `bm25-card-v2`: BM25 term weighting, common-word filtering, simple inflection normalization, query-coverage weighting, title bonus, and one result per card.
- New niche-tag hit rate at five: 0.85 (17/20). All 100 top-five results have distinct card IDs within each query.
- The 75 new evidence IDs were reviewed by both named members and reconciled in the supplied review package. The 25 reused labels plus 75 new labels cover all 100 captured results: 9 Yes, 89 No, 2 Unsure.
- Verified human hit rate at five: 0.35; precision at five: 0.09; MRR: 0.2083. These are distinct from the 0.85 niche-tag hit rate. Compared with the previous reviewed capture (0.20, 0.06, 0.15), the measured results improve, but exact query relevance remains limited.
- `eval/results/retrieval-top5-bm25-v2.json` is the live capture; `eval/retrieval-bm25-v2-labels.json` is the imported independent review. `eval/results/retrieval-bm25-v2-human-evaluation.json` contains reproducible combined metrics.
- Human review shows weak matches remain in several queries; the measured human hit rate is 0.35.
