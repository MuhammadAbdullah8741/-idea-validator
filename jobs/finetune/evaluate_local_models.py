"""Compare local base and LoRA models on held-out human-reviewed scorer examples."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from jobs.finetune.train_lora_cpu import compact_messages
from jobs.finetune.sft_v2_format import prompt_and_answer


def extract_json(text: str) -> dict:
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char == "{":
            try:
                value, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    raise ValueError("No JSON object in model output")


def summarize(name: str, rows: list[dict]) -> dict:
    valid_scores = [abs(row["score"] - row["gold_score"]) for row in rows if row["score"] is not None]
    predicted_scores = {row["score"] for row in rows if row["score"] is not None}
    return {
        "model": name,
        "examples": len(rows),
        "scored": len(valid_scores),
        "mae": round(statistics.mean(valid_scores), 4) if valid_scores else None,
        "within_one": round(sum(value <= 1 for value in valid_scores) / len(valid_scores), 4)
        if valid_scores else None,
        "json_validity": round(sum(row["json_valid"] for row in rows) / len(rows), 4),
        "valid_evidence_share": round(sum(row["citations_valid"] for row in rows) / len(rows), 4),
        "mean_latency_ms": round(statistics.mean(row["latency_ms"] for row in rows), 2),
        "distinct_predicted_scores": len(predicted_scores),
        "score_collapse_detected": (
            len({row["gold_score"] for row in rows}) > 1
            and len(predicted_scores) <= 1
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("base_model", type=Path)
    parser.add_argument("adapter", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-new-tokens", type=int, default=192)
    parser.add_argument("--prompt-format", choices=("v1", "v2"), default="v1")
    parser.add_argument("--skip-base", action="store_true")
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    records = [
        json.loads(line) for line in args.test_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records = [record for record in records if record.get("human_checked")]
    if args.limit:
        records = records[:args.limit]
    if not records:
        raise SystemExit("No human-reviewed test examples")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, dtype=torch.float32, low_cpu_mem_usage=True
    )
    model.eval()
    details = []
    model_names = ("finetuned",) if args.skip_base else ("base", "finetuned")
    for name in model_names:
        if name == "finetuned":
            model = PeftModel.from_pretrained(model, args.adapter)
            model.eval()
        for number, record in enumerate(records, 1):
            if args.prompt_format == "v2":
                prompt, _ = prompt_and_answer(record, tokenizer)
                allowed = {item["evidence_id"] for item in record["evidence"][:4]}
            else:
                messages = compact_messages(record)
                prompt = tokenizer.apply_chat_template(
                    messages[:2], tokenize=False, add_generation_prompt=True
                )
                allowed = {
                    item["evidence_id"] for item in json.loads(messages[1]["content"])["evidence"]
                }
            inputs = tokenizer(prompt, return_tensors="pt")
            started = time.perf_counter()
            with torch.no_grad():
                output = model.generate(
                    **inputs, max_new_tokens=args.max_new_tokens, do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            latency = (time.perf_counter() - started) * 1000
            raw = tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
            try:
                parsed = extract_json(raw)
                score = float(parsed["score"])
                if not 0 <= score <= 5:
                    score = None
                citations = parsed.get("evidence_ids", [])
                citations_valid = bool(citations) and set(citations).issubset(allowed)
                json_valid = True
            except (ValueError, KeyError, TypeError):
                score = None
                citations_valid = False
                json_valid = False
            details.append({
                "model": name, "example_id": record["example_id"],
                "gold_score": float(record["score"]), "score": score,
                "json_valid": json_valid, "citations_valid": citations_valid,
                "latency_ms": round(latency, 2), "raw_output": raw,
            })
            print(
                f"{name} {number}/{len(records)} latency_s={latency/1000:.1f} "
                f"score={score} json={json_valid} citations={citations_valid}", flush=True,
            )
    report = {
        "dataset": str(args.test_file),
        "reviewed_examples": len(records),
        "prompt_format": args.prompt_format,
        "max_new_tokens": args.max_new_tokens,
        "results": [summarize(name, [row for row in details if row["model"] == name])
                    for name in model_names],
        "details": details,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "details"}, indent=2))


if __name__ == "__main__":
    main()
