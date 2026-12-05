"""Evaluate score-only prompts on human-reviewed held-out examples."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from jobs.finetune.score_only_format import prompt_and_score


def summarize(rows: list[dict]) -> dict:
    parsed = [row for row in rows if row["predicted"] is not None]
    errors = [abs(row["predicted"] - row["gold"]) for row in parsed]
    scores = {row["predicted"] for row in parsed}
    return {
        "examples": len(rows), "parsed": len(parsed),
        "parse_rate": round(len(parsed) / len(rows), 4),
        "exact_accuracy": round(sum(row["predicted"] == row["gold"] for row in rows) / len(rows), 4),
        "mae_on_parsed": round(statistics.mean(errors), 4) if errors else None,
        "within_one_on_parsed": round(sum(error <= 1 for error in errors) / len(errors), 4)
        if errors else None,
        "distinct_predicted_scores": len(scores),
        "score_collapse_detected": len({row["gold"] for row in rows}) > 1 and len(scores) <= 1,
        "mean_latency_ms": round(statistics.mean(row["latency_ms"] for row in rows), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("base_model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    records = [
        json.loads(line) for line in args.test_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records = [row for row in records if row.get("human_checked") is True]
    if args.limit:
        records = records[:args.limit]
    if not records:
        raise SystemExit("No human-reviewed test examples")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, dtype=torch.float32, low_cpu_mem_usage=True
    )
    if args.adapter:
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()
    results = []
    for index, record in enumerate(records, 1):
        prompt, _ = prompt_and_score(record, tokenizer)
        inputs = tokenizer(prompt, return_tensors="pt")
        started = time.perf_counter()
        with torch.no_grad():
            output = model.generate(
                **inputs, max_new_tokens=3, do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        latency_ms = (time.perf_counter() - started) * 1000
        raw = tokenizer.decode(
            output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True
        ).strip()
        predicted = int(raw) if raw in {str(score) for score in range(6)} else None
        results.append({
            "example_id": record["example_id"], "dimension": record["dimension"],
            "gold": int(record["score"]), "predicted": predicted, "raw": raw,
            "latency_ms": round(latency_ms, 2),
        })
        print(
            f"{index}/{len(records)} gold={record['score']} predicted={predicted} "
            f"raw={raw!r} latency_s={latency_ms / 1000:.1f}", flush=True,
        )
    report = {
        "model": "adapter" if args.adapter else "base", "prompt_format": "reviewed-score-only-v2.1",
        "adapter": str(args.adapter) if args.adapter else None,
        "summary": summarize(results), "details": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
