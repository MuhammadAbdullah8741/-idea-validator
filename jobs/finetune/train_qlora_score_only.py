"""Train a reviewed-only, score-focused TinyLlama QLoRA experiment."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from jobs.finetune.score_only_format import (
    VALIDATION_IDEA_IDS,
    balanced_training_rows,
    prompt_and_score,
    reviewed_split,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_file", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--model", default="TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    parser.add_argument("--epochs", type=float, default=6.0)
    parser.add_argument("--per-score", type=int, default=8)
    parser.add_argument("--training-version", default="reviewed-score-only-v2.1")
    args = parser.parse_args()

    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, prepare_model_for_kbit_training
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            BitsAndBytesConfig,
            EarlyStoppingCallback,
        )
        from trl import SFTConfig, SFTTrainer
    except ImportError as exc:
        raise SystemExit("Install CUDA training dependencies first") from exc
    if not torch.cuda.is_available():
        raise SystemExit("This QLoRA experiment requires a CUDA GPU")

    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    records = [
        json.loads(line) for line in args.train_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    train, validation = reviewed_split(records)
    train_rows = balanced_training_rows(train, tokenizer, per_score=args.per_score)
    validation_rows = [
        dict(zip(("prompt", "completion"), prompt_and_score(record, tokenizer)))
        for record in validation
    ]
    use_bf16 = torch.cuda.get_device_capability()[0] >= 8
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=compute_dtype, bnb_4bit_use_double_quant=True,
        ),
        device_map="auto", dtype=compute_dtype,
    )
    model = prepare_model_for_kbit_training(model)
    trainer = SFTTrainer(
        model=model,
        args=SFTConfig(
            output_dir=str(args.output_dir), num_train_epochs=args.epochs,
            learning_rate=1e-4, per_device_train_batch_size=1,
            per_device_eval_batch_size=1, gradient_accumulation_steps=4,
            gradient_checkpointing=True, bf16=use_bf16, fp16=not use_bf16,
            logging_steps=5, save_strategy="epoch", eval_strategy="epoch",
            load_best_model_at_end=True, metric_for_best_model="eval_loss",
            greater_is_better=False, save_total_limit=2,
            report_to="none", max_length=1024, completion_only_loss=True,
            loss_type="nll", seed=42,
        ),
        train_dataset=Dataset.from_list(train_rows),
        eval_dataset=Dataset.from_list(validation_rows),
        processing_class=tokenizer,
        peft_config=LoraConfig(
            r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
            task_type="CAUSAL_LM", target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        ),
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )
    if not use_bf16:
        for parameter in trainer.model.parameters():
            if parameter.requires_grad and parameter.dtype != torch.float32:
                parameter.data = parameter.data.float()
    print(
        f"GPU={torch.cuda.get_device_name(0)} precision={compute_dtype} "
        f"reviewed_train={len(train)} balanced_train={len(train_rows)} "
        f"reviewed_validation={len(validation)}",
        flush=True,
    )
    result = trainer.train()
    evaluation = trainer.evaluate()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    trainer.model.eval()
    validation_predictions = []
    validation_error = None
    try:
        for record in validation:
            prompt, _ = prompt_and_score(record, tokenizer)
            inputs = tokenizer(prompt, return_tensors="pt").to(trainer.model.device)
            with torch.no_grad():
                generated = trainer.model.generate(
                    **inputs, max_new_tokens=3, do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            raw = tokenizer.decode(
                generated[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True
            ).strip()
            predicted = int(raw) if raw in {str(score) for score in range(6)} else None
            validation_predictions.append({
                "example_id": record["example_id"], "gold": int(record["score"]),
                "predicted": predicted, "raw": raw,
            })
    except Exception as exc:
        validation_error = f"{type(exc).__name__}: {exc}"
        print(
            f"Validation generation failed after adapter save: {validation_error}",
            flush=True,
        )
    metrics = {
        **result.metrics, **evaluation,
        "model": args.model, "training_version": args.training_version,
        "reviewed_train_examples": len(train), "balanced_train_rows": len(train_rows),
        "reviewed_validation_examples": len(validation),
        "validation_idea_ids": sorted(VALIDATION_IDEA_IDS),
        "train_score_counts": dict(sorted(Counter(int(r["score"]) for r in train).items())),
        "validation_score_counts": dict(sorted(Counter(int(r["score"]) for r in validation).items())),
        "validation_predictions": validation_predictions,
        "validation_generation_error": validation_error,
        "validation_parse_rate": sum(
            item["predicted"] is not None for item in validation_predictions
        ) / len(validation) if validation_error is None else None,
        "validation_exact_accuracy": sum(
            item["predicted"] == item["gold"] for item in validation_predictions
        ) / len(validation) if validation_error is None else None,
        "validation_distinct_predicted_scores": len({
            item["predicted"] for item in validation_predictions
            if item["predicted"] is not None
        }),
        "precision": str(compute_dtype), "gpu": torch.cuda.get_device_name(0),
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2, default=str), flush=True)


if __name__ == "__main__":
    main()
