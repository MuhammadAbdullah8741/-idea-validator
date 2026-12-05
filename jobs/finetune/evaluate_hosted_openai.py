"""Evaluate a hosted OpenAI scorer on the same reviewed v1 prompt as local models.

No request is made without OPENAI_API_KEY. Usage-based USD is an estimate, not
provider billing evidence. The output intentionally excludes the API key.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from jobs.finetune.evaluate_local_models import extract_json, summarize
from jobs.finetune.train_lora_cpu import compact_messages


PRICING_URL = "https://developers.openai.com/api/docs/models/gpt-6-luna"
INPUT_PER_MILLION = 0.10
CACHED_INPUT_PER_MILLION = 0.01
OUTPUT_PER_MILLION = 0.50
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def api_key() -> str:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if key:
        return key
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("OPENAI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def reviewed_records(path: Path) -> list[dict]:
    return [
        record for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and (record := json.loads(line)).get("human_checked")
    ]


def response_text(response: dict) -> str:
    return "".join(
        item.get("text", "")
        for block in response.get("output", [])
        for item in block.get("content", [])
        if item.get("type") == "output_text"
    )


def cost_usd(usage: dict) -> float:
    input_tokens = int(usage.get("input_tokens", 0))
    cached = int(usage.get("input_tokens_details", {}).get("cached_tokens", 0))
    output_tokens = int(usage.get("output_tokens", 0))
    return round(
        ((input_tokens - cached) * INPUT_PER_MILLION
         + cached * CACHED_INPUT_PER_MILLION
         + output_tokens * OUTPUT_PER_MILLION) / 1_000_000,
        8,
    )


def call_model(record: dict, key: str, model: str, api_url: str) -> tuple[dict, float]:
    payload = {
        "model": model,
        "input": compact_messages(record)[:2],
        "reasoning": {"effort": "none"},
        "max_output_tokens": 192,
        "store": False,
    }
    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=90) as response:
        result = json.load(response)
    return result, round((time.perf_counter() - started) * 1000, 2)


def evaluate_record(record: dict, response: dict, latency_ms: float) -> dict:
    raw = response_text(response)
    allowed = {item["evidence_id"] for item in record["evidence"][:4]}
    score = None
    json_valid = False
    citations_valid = False
    try:
        parsed = extract_json(raw)
        score = float(parsed["score"])
        if not 0 <= score <= 5:
            score = None
        citations = parsed.get("evidence_ids", [])
        citations_valid = bool(citations) and set(citations).issubset(allowed)
        json_valid = True
    except (ValueError, KeyError, TypeError):
        pass
    usage = response.get("usage") or {}
    return {
        "model": "hosted", "example_id": record["example_id"],
        "gold_score": float(record["score"]), "score": score,
        "json_valid": json_valid, "citations_valid": citations_valid,
        "latency_ms": latency_ms, "raw_output": raw,
        "input_tokens": int(usage.get("input_tokens", 0)),
        "output_tokens": int(usage.get("output_tokens", 0)),
        "cached_input_tokens": int(usage.get("input_tokens_details", {}).get("cached_tokens", 0)),
        "estimated_cost_usd": cost_usd(usage),
        "response_id": response.get("id"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--api-url", default="https://api.openai.com/v1/responses")
    parser.add_argument("--preflight", action="store_true", help="Validate inputs without API requests")
    args = parser.parse_args()
    records = reviewed_records(args.test_file)
    if not records:
        raise SystemExit("No human-reviewed test examples")
    if args.preflight:
        print(json.dumps({"reviewed_examples": len(records), "model": args.model,
                          "prompt_format": "compact-v1", "api_requests": 0}, indent=2))
        return
    key = api_key()
    if not key:
        raise SystemExit("OPENAI_API_KEY is missing; no hosted request was made")
    details = []
    for number, record in enumerate(records, 1):
        try:
            response, latency = call_model(record, key, args.model, args.api_url)
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"Hosted request {number}/{len(records)} failed with HTTP {exc.code}; "
                             "earlier completed requests remain unreported") from exc
        row = evaluate_record(record, response, latency)
        details.append(row)
        print(f"hosted {number}/{len(records)} score={row['score']} "
              f"json={row['json_valid']} citations={row['citations_valid']}", flush=True)
    result = summarize("hosted", details)
    result["input_tokens"] = sum(item["input_tokens"] for item in details)
    result["output_tokens"] = sum(item["output_tokens"] for item in details)
    result["estimated_cost_usd"] = round(sum(item["estimated_cost_usd"] for item in details), 8)
    report = {
        "dataset": str(args.test_file), "reviewed_examples": len(records),
        "model": args.model, "prompt_format": "compact-v1", "max_output_tokens": 192,
        "pricing_reference": PRICING_URL, "cost_is_estimate": True,
        "pricing_usd_per_million": {"input": INPUT_PER_MILLION,
                                    "cached_input": CACHED_INPUT_PER_MILLION,
                                    "output": OUTPUT_PER_MILLION},
        "result": result, "details": details,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "details"}, indent=2))


if __name__ == "__main__":
    main()
