# Jobs

This directory contains repeatable ingestion, fine-tuning, and evaluation jobs. Each job must be safe to rerun, produce versioned outputs, and write trace and evaluation metadata.

- `finetune/`: human-gated dataset generation, idea-level splitting, QLoRA training, and endpoint comparison for the six-dimension scorer.
- `replay_run.py`: authenticated artifact verification and opt-in controlled replay with drift detection.
