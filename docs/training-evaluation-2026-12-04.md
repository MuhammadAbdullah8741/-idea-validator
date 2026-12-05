# TinyLlama 1.1B first training run and held-out evaluation

The first QLoRA adapter completed two epochs on a Colab T4. The imported archive
passed integrity checks, and a local CPU forward pass loaded the adapter with
the TinyLlama 1.1B base model. Training took 479.8 seconds over 60 optimizer
steps; reported mean training loss was 0.9450. These figures establish that the run
completed, not that the scorer is accurate.

The same 11 human-reviewed held-out test examples were sent to the base model
and the fine-tuned adapter on CPU. Both used compact prompts with the first four
evidence items (quotes shortened to 160 characters) and a 192-token response
limit. The full test split has 60 examples, of which 11 are human-reviewed. The
compact prompt differs from the full-context training prompt, so citation
results may be affected by that mismatch. This is a local two-model comparison;
the hosted-model comparison and cost measurement are still outstanding.

| Metric | Base | Fine-tuned |
| --- | ---: | ---: |
| Reviewed examples | 11 | 11 |
| Outputs with a parsed score | 0 | 8 |
| JSON validity | 0.0000 | 0.7273 |
| Valid evidence-ID share | 0.0000 | 0.3636 |
| Mean absolute error, among parsed scores | n/a | 2.4625 |
| Within one point, among parsed scores | n/a | 0.2500 |
| Mean CPU latency per score | 61.16 s | 46.65 s |

The base model often generated explanatory text rather than a complete JSON
score. Fine-tuning improved output format under this test, but the resulting
scorer fails the project's 95% JSON and citation validity gate. In one reviewed
`demand_pain` case (`score_1e2f1460223d5217`), the human score was 4.0 and the
fine-tuned model returned 0.9 despite valid JSON and citations. This is a
concrete case where fine-tuning did not provide a useful score.

The first training script supplied a conversational `messages` dataset to
TRL's SFTTrainer without assistant-only loss. According to TRL's documented
default, that trains on the whole conversation rather than only the target
answer. A second experiment should use prompt-completion examples and loss on
the completion, while preserving the first adapter and this evaluation.

The second experiment is prepared in `jobs/finetune/colab_tinyllama_1b_v2.ipynb`.
It uses 216 training examples and 24 validation examples separated by idea ID;
the 60-example test split remains held out. Local format preflight found a
maximum of 893 tokens per prompt and answer against a 1024-token limit. A TRL
trainer preflight verified 642 prompt tokens masked from loss and 143 answer
tokens trainable in a sample. The completed v2 run and held-out results are in
`docs/training-evaluation-v2-2026-12-04.md`.

Machine-readable evidence: `artifacts/scorer-qlora/import_manifest.json` and
`artifacts/evaluation-base-vs-finetuned.json`. Model artifacts are ignored by
Git because of their size and must be kept in a separate storage location for
handoff.
