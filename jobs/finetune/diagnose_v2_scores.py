"""Probe v2 score-token preferences on reviewed and generated examples."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from jobs.finetune.sft_v2_format import prompt_and_answer


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    root = Path(__file__).resolve().parents[2]
    train = read(root / "jobs/finetune/datasets/split/train.jsonl")
    test = read(root / "jobs/finetune/datasets/split/test.jsonl")
    counts = defaultdict(Counter)
    for record in train:
        counts[(record["dimension"], bool(record.get("human_checked")))][record["score"]] += 1

    selected = []
    for label, records, reviewed in (
        ("train_reviewed", train, True),
        ("train_generated", train, False),
        ("test_reviewed", test, True),
    ):
        for target in (0.0, 1.0, 4.0, 5.0):
            match = next((r for r in records if bool(r.get("human_checked")) == reviewed
                          and r["score"] == target), None)
            if match is not None:
                selected.append((label, match))

    torch.set_num_threads(min(4, torch.get_num_threads()))
    tokenizer = AutoTokenizer.from_pretrained(root / "artifacts/tinyllama-1.1b")
    model = AutoModelForCausalLM.from_pretrained(
        root / "artifacts/tinyllama-1.1b", dtype=torch.float32, low_cpu_mem_usage=True
    )
    model = PeftModel.from_pretrained(model, root / "artifacts/scorer-qlora-v2")
    model.eval()
    probes = []
    for group, record in selected:
        prompt, _ = prompt_and_answer(record, tokenizer)
        prefix = prompt + json.dumps({"dimension": record["dimension"]}, separators=(",", ":"))[:-1] + ',"score":'
        inputs = tokenizer(prefix + " ", return_tensors="pt")
        with torch.no_grad():
            logits = model(**inputs).logits[0, -1]
        candidates = {}
        for score in range(6):
            ids = tokenizer.encode(str(score), add_special_tokens=False)
            candidates[str(score)] = round(float(logits[ids[-1]]), 3)
        best = max(candidates, key=candidates.get)
        probes.append({
            "group": group, "example_id": record["example_id"],
            "dimension": record["dimension"], "gold_score": record["score"],
            "preferred_integer": best, "integer_logits": candidates,
        })
        print(f"{group} {record['dimension']} gold={record['score']} preferred={best}", flush=True)
    report = {
        "train_score_counts_by_dimension_and_review": {
            f"{dimension}:{'reviewed' if reviewed else 'generated'}": dict(sorted(counter.items()))
            for (dimension, reviewed), counter in sorted(counts.items())
        },
        "probes": probes,
    }
    output = root / "artifacts/diagnose-v2-scores.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
