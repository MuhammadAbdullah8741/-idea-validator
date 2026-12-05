"""Train TinyLlama QLoRA on scorer answers only, with idea-grouped validation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jobs.finetune.sft_v2_format import prompt_and_answer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_file", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--model", default="TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    args = parser.parse_args()

    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        raise SystemExit("Install the CUDA training dependencies first") from exc
    if not torch.cuda.is_available():
        raise SystemExit("This QLoRA experiment requires a CUDA GPU")

    use_bf16 = torch.cuda.get_device_capability()[0] >= 8
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    records = [
        json.loads(line) for line in args.train_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ideas = sorted({record["idea_id"] for record in records})
    validation_ids = set(ideas[::10])
    if not validation_ids or validation_ids == set(ideas):
        raise ValueError("Need distinct train and validation idea groups")

    def formatted(group: str) -> Dataset:
        rows = []
        for record in records:
            if (record["idea_id"] in validation_ids) != (group == "validation"):
                continue
            prompt, completion = prompt_and_answer(record, tokenizer)
            rows.append({"prompt": prompt, "completion": completion})
        return Dataset.from_list(rows)

    train_dataset = formatted("train")
    eval_dataset = formatted("validation")
    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype, bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model, quantization_config=quantization, device_map="auto", dtype=compute_dtype,
    )
    model = prepare_model_for_kbit_training(model)
    peft_config = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    )
    config = SFTConfig(
        output_dir=str(args.output_dir), num_train_epochs=args.epochs,
        learning_rate=args.learning_rate, per_device_train_batch_size=1,
        per_device_eval_batch_size=1, gradient_accumulation_steps=8,
        gradient_checkpointing=True, bf16=use_bf16, fp16=not use_bf16,
        logging_steps=10, save_strategy="epoch", eval_strategy="epoch",
        report_to="none", max_length=1024,
        completion_only_loss=True, loss_type="nll",
    )
    trainer = SFTTrainer(
        model=model, args=config, train_dataset=train_dataset, eval_dataset=eval_dataset,
        processing_class=tokenizer, peft_config=peft_config,
    )
    if not use_bf16:
        for parameter in trainer.model.parameters():
            if parameter.requires_grad and parameter.dtype != torch.float32:
                parameter.data = parameter.data.float()
    print(
        f"GPU={torch.cuda.get_device_name(0)} precision={compute_dtype} "
        f"train={len(train_dataset)} validation={len(eval_dataset)} "
        f"validation_ideas={len(validation_ids)}",
        flush=True,
    )
    result = trainer.train()
    evaluation = trainer.evaluate()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    metrics = {
        **result.metrics, **evaluation,
        "model": args.model, "training_version": "completion-only-v2",
        "train_examples": len(train_dataset), "validation_examples": len(eval_dataset),
        "validation_ideas": len(validation_ids),
        "precision": str(compute_dtype), "gpu": torch.cuda.get_device_name(0),
    }
    (args.output_dir / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2, default=str), flush=True)


if __name__ == "__main__":
    main()
