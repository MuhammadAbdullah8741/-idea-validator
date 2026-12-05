# Scorer fine-tuning pipeline

## Track A accepted v3 score-only run

Fresh independent Track A sheets were received after the v3 notebook was
prepared. The v3 adapter was subsequently received and evaluated: 11/11
parseable held-out scores, 2/11 exact, and 2.0909 mean absolute error. It is
not approved for automatic scoring; see
`docs/score-only-v3-track-a-results.md`. The fresh sheets' 35 numeric
consensus labels are imported with
`python -m jobs.finetune.import_track_a_consensus --fresh` into the separate
84-row v4 dataset. The new self-contained notebook is
`jobs/finetune/colab_tinyllama_1b_v4_fresh_track_a.ipynb`. Both v3 and v4
Colab adapter ZIPs were returned and evaluated on the same held-out set. V4
has the best measured error, 1.0909, but only 4/11 exact matches and is not
approved for automatic scoring. See
`docs/fresh-track-a-and-track-b-status-2026-12-05.md`.

The user-confirmed Track A consensus is imported by
`python -m jobs.finetune.import_track_a_consensus`. The separate 29-row label
file and combined 78-row training input are under `jobs/finetune/datasets/`.
Validation and test ideas remain isolated. The self-contained Colab notebook
is `jobs/finetune/colab_tinyllama_1b_v3_track_a.ipynb`.

The v3 and v4 Colab runs and independent eleven-case local evaluations are
complete. The local CPU environment cannot execute the four-bit QLoRA trainer.
Threshold 70-versus-80 replay results are in
`docs/track-a-accepted-v3-run.md`; the deployed threshold remains 70 while
Track B's independent holdout is unfinished.

This pipeline turns Knowledge Base cards into six-dimension scoring examples. Drafts start with `human_checked=false`; `review_dataset.py` records individual sign-off, while `import_track_a_consensus.py` records the separately submitted, user-confirmed Track A consensus and its source ZIP checksum.

## Current score-collapse follow-up

The v2 adapter returned score `1.0` on all 11 human-reviewed test cases. Its
training split included 191 unchecked generated rows with repeated scores and
generic reasons. The next independent review package is in
`outputs/scorer-review-v3/`: 36 blind cases from six train-only ideas, two
separate reviewer workbooks, rubric anchors, and evidence links. The package
instructions explain how to score or abstain. The submitted files produced 26
agreed abstentions and 10 agreed score-zero labels that cite the idea's own
source card. They are archived and audited in
`outputs/scorer-review-v3/review-audit.md`, but do not make a new model run ready.
The next review set needs actual proposed ideas and relevant independent evidence.

A separate reviewed-only score-focused experiment is prepared in
`jobs/finetune/colab_tinyllama_1b_v2_scoreonly.ipynb`. It uses the existing 49
reviewed pre-test examples, a separate-idea validation split, and a one-digit
target. It completed on Colab, but held-out score accuracy was 1/11 and mean
absolute error was 1.8182; the adapter is not approved for automatic scoring.
See `docs/training-score-only-plan-2026-12-05.md` for metrics and limitations.

## Readiness contract

Training is permitted only when validation finds at least 300 examples, at least 60 explicitly reviewed examples, all six dimensions, rounded score levels 0-5, valid cited evidence IDs, unique example IDs, and no idea overlap with the rubric-tuning set. The split is deterministic and grouped by `idea_id`, so one idea cannot appear in both train and test.

Run from the repository root:

```powershell
python -m jobs.finetune.build_dataset jobs/finetune/datasets/drafts.jsonl
python -m jobs.finetune.prepare_review_queue jobs/finetune/datasets/drafts.jsonl jobs/finetune/datasets/review-queue.jsonl
python -m jobs.finetune.review_dataset jobs/finetune/datasets/review-queue.jsonl score_ID --reviewer "Name" --score 4 --reason "Reviewed reason"
python -m jobs.finetune.merge_reviews jobs/finetune/datasets/drafts.jsonl jobs/finetune/datasets/review-queue.jsonl jobs/finetune/datasets/reviewed.jsonl
python -m jobs.finetune.validate_dataset jobs/finetune/datasets/reviewed.jsonl --tuning-ideas jobs/finetune/datasets/tuning_idea_ids.json
python -m jobs.finetune.split_dataset jobs/finetune/datasets/reviewed.jsonl jobs/finetune/datasets/split
```

After the gate passes, install the GPU-only dependencies in a CUDA environment and train:

The assignment specifies a 1B to 3B open model with LoRA or QLoRA. The default is
`TinyLlama/TinyLlama-1.1B-Chat-v1.0`, within that range.

For Colab, upload `jobs/finetune/colab_tinyllama_1b.ipynb` and select a GPU runtime.
The notebook embeds the validated 240/60 train/test split, installs dependencies,
runs the two-epoch QLoRA command, prints metrics, and downloads the adapter.
The notebook is a prepared artifact; it is not evidence that training has run.

```powershell
pip install -r jobs/finetune/requirements-training.txt
python -m jobs.finetune.train_qlora jobs/finetune/datasets/split/train.jsonl artifacts/scorer-qlora
```

The training command checks for a CUDA GPU before loading the model and chooses BF16
when the device supports it, otherwise FP16. The local project machine has only
Intel Iris Xe graphics, so QLoRA cannot execute locally. Copy the repository and
the validated split to a CUDA host, install the GPU dependencies there, and run
the command above. A completed run must produce adapter files and
`training_metrics.json` in `artifacts/scorer-qlora`; do not report a trained model
until those files exist and evaluation has run.

## Local CPU option

For a machine without CUDA, `train_lora_cpu.py` trains a plain LoRA adapter on
TinyLlama 1.1B. It uses a shorter, compact evidence prompt so the assistant answer
fits in the training context. This is a separate experiment from the QLoRA run;
compare it against the same held-out ideas before claiming improvement. On the
project laptop (16 GB RAM, four CPU cores), expect a slow run.

```powershell
py -3.14 -m venv .venv-training-cpu
.venv-training-cpu\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv-training-cpu\Scripts\python.exe -m pip install -r jobs\finetune\requirements-training-cpu.txt
.venv-training-cpu\Scripts\python.exe -m jobs.finetune.train_lora_cpu jobs\finetune\datasets\split\train.jsonl artifacts\scorer-lora-cpu
```

Use `--max-steps 1` and a different output directory for a speed/memory smoke run.
Only a full run with `completed_full_run=true` in `training_metrics.json` counts
as a trained CPU adapter.

Evaluate the base, fine-tuned, and hosted scorer-compatible endpoints against the same reviewed test set:

```powershell
python -m jobs.finetune.evaluate_models jobs/finetune/datasets/split/test.jsonl artifacts/evaluation.json --endpoint base=http://localhost:8011 --endpoint finetuned=http://localhost:8008 --endpoint hosted=http://localhost:8012 --agenticops-url http://localhost:8009 --dataset-version reviewed-test@v1
```

The evaluator reports mean absolute error, within-one accuracy, JSON validity, evidence-ID validity, and latency. When M13 is supplied, it registers an immutable comparison record keyed by an explicit evaluation ID or the test-file hash. Cost should be appended from the hosting provider's billing export because it cannot be inferred reliably from latency.
