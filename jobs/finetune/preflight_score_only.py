"""Validate reviewed-only score data and TRL completion masking without a GPU."""

from __future__ import annotations

import json
from pathlib import Path

from datasets import Dataset
from transformers import AutoTokenizer, LlamaConfig, LlamaForCausalLM
from trl import SFTConfig, SFTTrainer

from jobs.finetune.score_only_format import (
    balanced_training_rows,
    prompt_and_score,
    reviewed_split,
)


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    records = read(root / "jobs/finetune/datasets/split/train.jsonl")
    test = read(root / "jobs/finetune/datasets/split/test.jsonl")
    train, validation = reviewed_split(records)
    if {r["idea_id"] for r in train + validation} & {r["idea_id"] for r in test}:
        raise AssertionError("Reviewed training ideas overlap held-out test ideas")
    tokenizer = AutoTokenizer.from_pretrained(root / "artifacts/tinyllama-1.1b")
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    rows = balanced_training_rows(train, tokenizer)
    lengths = [
        len(tokenizer(prompt + completion, add_special_tokens=False).input_ids)
        for record in train + validation
        for prompt, completion in [prompt_and_score(record, tokenizer)]
    ]
    if max(lengths) > 1024:
        raise AssertionError("Score answer would be truncated")
    model = LlamaForCausalLM(LlamaConfig(
        vocab_size=len(tokenizer), hidden_size=64, intermediate_size=128,
        num_hidden_layers=1, num_attention_heads=4, num_key_value_heads=4,
    ))
    trainer = SFTTrainer(
        model=model,
        args=SFTConfig(
            output_dir=str(root / "artifacts/score-only-preflight"),
            max_length=1024, completion_only_loss=True,
            per_device_train_batch_size=1, report_to="none", use_cpu=True,
        ),
        train_dataset=Dataset.from_list(rows[:1]), processing_class=tokenizer,
    )
    row = trainer.train_dataset[0]
    labels = trainer.data_collator([row])["labels"][0].tolist()
    masked = sum(label == -100 for label in labels)
    trainable = sum(label != -100 for label in labels)
    if masked < 100 or not 1 <= trainable <= 4:
        raise AssertionError(f"Expected score-only loss, got {masked=} {trainable=}")
    print(json.dumps({
        "reviewed_train": len(train), "reviewed_validation": len(validation),
        "balanced_train_rows": len(rows), "held_out_test": len(test),
        "max_prompt_answer_tokens": max(lengths),
        "masked_prompt_tokens": masked, "trainable_score_answer_tokens": trainable,
    }, indent=2))


if __name__ == "__main__":
    main()
