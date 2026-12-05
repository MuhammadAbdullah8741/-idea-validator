"""Evaluate Gemini Flash-Lite on the reviewed scorer holdout.

The free-tier price is zero within quota. The API does not identify the account
billing tier, so the report also shows a paid-tier estimate for transparency.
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
from jobs.finetune.evaluate_hosted_openai import reviewed_records
from jobs.finetune.train_lora_cpu import compact_messages


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PRICING_URL = "https://ai.google.dev/gemini-api/docs/pricing"
PAID_INPUT_PER_MILLION = 0.30
PAID_OUTPUT_PER_MILLION = 2.50


def api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def call_model(record: dict, key: str, model: str) -> tuple[dict, float]:
    messages = compact_messages(record)
    payload = {
        "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
        "contents": [{"role": "user", "parts": [{"text": messages[1]["content"]}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 192},
    }
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                result = json.load(response)
            return result, round((time.perf_counter() - started) * 1000, 2)
        except urllib.error.HTTPError as error:
            if error.code != 503 or attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    raise AssertionError("unreachable")


def evaluate_record(record: dict, response: dict, latency_ms: float) -> dict:
    candidates = response.get("candidates") or []
    raw = "".join(
        part.get("text", "")
        for candidate in candidates
        for part in candidate.get("content", {}).get("parts", [])
    )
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
    usage = response.get("usageMetadata") or {}
    input_tokens = int(usage.get("promptTokenCount", 0))
    output_tokens = int(usage.get("candidatesTokenCount", 0))
    paid_estimate = round(
        (input_tokens * PAID_INPUT_PER_MILLION + output_tokens * PAID_OUTPUT_PER_MILLION)
        / 1_000_000, 8,
    )
    return {
        "model": "hosted", "example_id": record["example_id"],
        "gold_score": float(record["score"]), "score": score,
        "json_valid": json_valid, "citations_valid": citations_valid,
        "latency_ms": latency_ms, "raw_output": raw,
        "input_tokens": input_tokens, "output_tokens": output_tokens,
        "free_tier_cost_usd": 0.0,
        "paid_standard_estimate_usd": paid_estimate,
        "response_id": response.get("responseId"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    parser.add_argument("--preflight", action="store_true", help="Validate without API requests")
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
        raise SystemExit("GEMINI_API_KEY is missing; no hosted request was made")
    details = []
    for number, record in enumerate(records, 1):
        try:
            response, latency = call_model(record, key, args.model)
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"Gemini request {number}/{len(records)} failed with HTTP {exc.code}") from exc
        row = evaluate_record(record, response, latency)
        details.append(row)
        print(f"hosted {number}/{len(records)} score={row['score']} "
              f"json={row['json_valid']} citations={row['citations_valid']}", flush=True)
    result = summarize("hosted", details)
    result["input_tokens"] = sum(item["input_tokens"] for item in details)
    result["output_tokens"] = sum(item["output_tokens"] for item in details)
    result["free_tier_cost_usd"] = 0.0
    result["paid_standard_estimate_usd"] = round(
        sum(item["paid_standard_estimate_usd"] for item in details), 8
    )
    report = {
        "dataset": str(args.test_file), "reviewed_examples": len(records),
        "model": args.model, "prompt_format": "compact-v1", "max_output_tokens": 192,
        "pricing_reference": PRICING_URL, "cost_is_estimate": True,
        "billing_tier_verified": False,
        "cost_note": "Free tier is USD 0 within quota; verify the account tier in AI Studio.",
        "result": result, "details": details,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "details"}, indent=2))


if __name__ == "__main__":
    main()
