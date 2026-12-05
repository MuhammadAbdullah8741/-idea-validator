# TinyLlama 1.1B second training run and held-out evaluation

The completion-only QLoRA v2 adapter was trained on a Colab Tesla T4 for two
epochs: 216 training examples, 24 validation examples from separate idea groups,
54 optimizer steps, 224.9 seconds, training loss 0.2528, validation loss 0.0780.
The ZIP archive passed integrity checks, the base-model reference matched
TinyLlama 1.1B, and a local CPU forward pass loaded the imported adapter.
These checks establish that the run and import completed.

The v2 adapter was then evaluated on all 11 human-reviewed examples in the
held-out test split, using the same compact prompt format as v2 training, the
first four evidence items, and a 256-token output limit.

| Metric | V2 adapter |
| --- | ---: |
| Reviewed examples | 11 |
| Parsed scores | 11/11 |
| JSON validity | 11/11 |
| Valid evidence-ID share | 11/11 |
| Mean absolute score error | 1.5455 |
| Scores within one point | 6/11 |
| Mean CPU latency per score | 41.16 s |

**Critical failure:** Every generated score was `1.0`, while the human-reviewed
scores ranged from 0 to 5. The model learned the JSON structure and evidence-ID
format but did not learn useful score variation. It should not replace the
deterministic scoring fallback or be used for automatic scoring.

The v1 evaluation used a different prompt and a 192-token limit, so its metrics
are context rather than a controlled v1 versus v2 comparison. The 11-case set is
also too small to establish general model quality. Training and validation loss
did not predict this held-out scoring failure. A hosted-model comparison and
cost measurement remain outstanding.

Machine-readable records are in `artifacts/scorer-qlora-v2/import_manifest.json`
and `artifacts/evaluation-v2-heldout.json`. Model artifacts are Git-ignored and
must be retained separately for handoff.

## Score-collapse investigation

The 240-record pre-test training split contained 49 human-reviewed records and
191 unchecked generated records. Every unchecked record within each dimension
had the same score: competition 4.5 (33 records), demand pain 1.7 (31),
differentiation 1.5 (31), feasibility 5.0 (32), learning 2.5 (32), and risk 5.0
(32). Most of their answers also used the same generic reason template. The
reviewed records had varied scores. This gives the model much more repeated
format text than informative score decisions. Completion-only loss fixed which
tokens were trained but did not emphasize the score token over the long JSON
answer.

A score-token logit probe preferred `1` on selected reviewed training records
whose labels were 0, 4, and 5, on an unchecked training record labeled 5, and
on reviewed test records labeled 0, 4, and 5. This confirms that the failure is
visible on training examples too, rather than being limited to held-out prompt
format or the JSON parser. The audit is in `artifacts/diagnose-v2-scores.json`.
The precise contribution of repetitive labels versus optimization cannot be
separated from this single run.

The endpoint evaluator now flags a constant predicted score when the reviewed
gold labels vary, and rejects that result even if JSON and citations pass.
Empty citation lists no longer count as valid. Both current adapters remain
unapproved. The next training run should use a larger, genuinely reviewed,
score-diverse set and a score-focused objective; rerunning this dataset with a
new seed is not supported by these results.
