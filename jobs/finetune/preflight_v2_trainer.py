"""Check that TRL masks the prompt and trains on the answer tokens only."""

from __future__ import annotations

import json
from pathlib import Path

from datasets import Dataset
from transformers import AutoTokenizer, LlamaConfig, LlamaForCausalLM
from trl import SFTConfig, SFTTrainer

from jobs.finetune.sft_v2_format import prompt_and_answer


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    train_file = root / "jobs/finetune/datasets/split/train.jsonl"
    record = json.loads(train_file.read_text(encoding="utf-8").splitlines()[0])
    tokenizer = AutoTokenizer.from_pretrained(root / "artifacts/tinyllama-1.1b")
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    prompt, answer = prompt_and_answer(record, tokenizer)
    model = LlamaForCausalLM(LlamaConfig(
        vocab_size=len(tokenizer), hidden_size=64, intermediate_size=128,
        num_hidden_layers=1, num_attention_heads=4, num_key_value_heads=4,
    ))
    trainer = SFTTrainer(
        model=model,
        args=SFTConfig(
            output_dir=str(root / "artifacts/v2-trainer-preflight"),
            max_length=1024, completion_only_loss=True,
            per_device_train_batch_size=1, report_to="none", use_cpu=True,
        ),
        train_dataset=Dataset.from_list([{"prompt": prompt, "completion": answer}]),
        processing_class=tokenizer,
    )
    row = trainer.train_dataset[0]
    batch = trainer.data_collator([row])
    labels = batch["labels"][0].tolist()
    mask = row.get("completion_mask")
    if mask is not None:
        if not any(value == 0 for value in mask) or not any(value == 1 for value in mask):
            raise AssertionError("Prompt/completion mask missing or incomplete")
        if any(label != -100 for label, value in zip(labels, mask) if value == 0):
            raise AssertionError("Prompt tokens contribute to loss")
        if not any(label != -100 for label, value in zip(labels, mask) if value == 1):
            raise AssertionError("No answer token contributes to loss")
    else:
        if "labels" not in row:
            raise AssertionError(f"Trainer has neither completion mask nor labels: {list(row)}")
        if not any(label == -100 for label in labels):
            raise AssertionError("Prompt tokens contribute to loss")
        if not any(label != -100 for label in labels):
            raise AssertionError("No answer token contributes to loss")
    print(json.dumps({
        "prompt_masked_tokens": sum(label == -100 for label in labels),
        "answer_trainable_tokens": sum(label != -100 for label in labels),
        "total_tokens": len(labels),
        "completion_only_loss": True,
    }, indent=2))


if __name__ == "__main__":
    main()
