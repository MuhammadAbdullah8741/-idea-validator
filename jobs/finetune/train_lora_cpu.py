"""Train a 1.1B scorer LoRA adapter on CPU for machines without CUDA."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


DEFAULT_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"


def compact_messages(record: dict) -> list[dict[str, str]]:
    evidence = [
        {"evidence_id": item["evidence_id"], "quote": item["quote"][:160],
         "source": item["source"], "url": item["url"]}
        for item in record["evidence"][:4]
    ]
    allowed = {item["evidence_id"] for item in evidence}
    user = {
        "dimension": record["dimension"], "idea": record["idea"],
        "profile": record.get("profile", {}), "evidence": evidence,
        "features": record.get("features", {}),
        "rubric_version": record["rubric_version"],
    }
    answer = {
        "dimension": record["dimension"], "score": record["score"],
        "confidence": record["confidence"],
        "evidence_ids": [item for item in record["evidence_ids"] if item in allowed],
        "reason": record["reason"], "rubric_version": record["rubric_version"],
        "abstained": False,
    }
    return [
        {"role": "system", "content": "Score one startup idea dimension. Return only valid JSON and cite only supplied evidence IDs."},
        {"role": "user", "content": json.dumps(user, ensure_ascii=False, sort_keys=True)},
        {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False, sort_keys=True)},
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_file", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--max-steps", type=int, default=0,
                        help="Optimizer steps for a smoke run; 0 trains all epochs")
    args = parser.parse_args()
    if args.epochs < 1 or args.max_length < 128 or args.gradient_accumulation < 1:
        parser.error("epochs, max-length, and gradient-accumulation must be positive")

    try:
        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise SystemExit("Install the CPU training dependencies first; see jobs/finetune/README.md") from exc

    records = [json.loads(line) for line in args.train_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not records:
        raise SystemExit("Training split is empty")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    print(f"Loading {args.model} on CPU", flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float32, low_cpu_mem_usage=True
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model = get_peft_model(model, LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules=["q_proj", "v_proj"],
    ))
    model.train()
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=args.learning_rate)
    optimizer.zero_grad(set_to_none=True)
    started = time.monotonic()
    steps = 0
    examples = 0
    truncated = 0
    losses = []
    for _ in range(args.epochs):
        for record in records:
            messages = compact_messages(record)
            encoded_prompt = tokenizer.apply_chat_template(
                messages[:2], tokenize=True, add_generation_prompt=True
            )
            prompt = encoded_prompt if isinstance(encoded_prompt, list) else encoded_prompt["input_ids"]
            answer = tokenizer(messages[2]["content"], add_special_tokens=False).input_ids
            answer.append(tokenizer.eos_token_id)
            budget = args.max_length - len(answer)
            if budget <= 0:
                raise ValueError("Assistant answer exceeds max-length")
            if len(prompt) > budget:
                prompt = prompt[-budget:]
                truncated += 1
            ids = prompt + answer
            labels = [-100] * len(prompt) + answer
            output = model(
                input_ids=torch.tensor([ids]),
                attention_mask=torch.ones((1, len(ids)), dtype=torch.long),
                labels=torch.tensor([labels]),
            )
            loss = output.loss / args.gradient_accumulation
            loss.backward()
            losses.append(float(output.loss.detach()))
            examples += 1
            if examples % args.gradient_accumulation == 0:
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                steps += 1
                print(f"step={steps} examples={examples} loss={losses[-1]:.4f} elapsed_s={time.monotonic()-started:.1f}", flush=True)
                if args.max_steps and steps >= args.max_steps:
                    break
        if args.max_steps and steps >= args.max_steps:
            break
    if examples % args.gradient_accumulation and not args.max_steps:
        optimizer.step()
        steps += 1
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    metrics = {
        "model": args.model, "method": "cpu-lora", "epochs_requested": args.epochs,
        "max_steps": args.max_steps, "completed_full_run": args.max_steps == 0,
        "examples_seen": examples, "optimizer_steps": steps,
        "mean_training_loss": sum(losses) / len(losses),
        "prompt_truncations": truncated, "elapsed_seconds": time.monotonic() - started,
        "max_length": args.max_length, "gradient_accumulation": args.gradient_accumulation,
    }
    (args.output_dir / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2), flush=True)


if __name__ == "__main__":
    main()
