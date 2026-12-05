from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time
import urllib.request
from pathlib import Path
from typing import Any

from jobs.finetune.dataset import read_jsonl


def post(url: str, payload: dict[str, Any]) -> tuple[dict[str, Any], float]:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST"
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
    return result, (time.perf_counter() - started) * 1000


def post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def score_payload(record: dict[str, Any]) -> dict[str, Any]:
    return {
        key: record.get(key, {})
        for key in ("dimension", "idea", "profile", "evidence", "features", "rubric_version")
    }


def evaluate(name: str, url: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    errors, latencies, valid_citations, valid_json = [], [], 0, 0
    predicted_scores = []
    for record in records:
        try:
            response, latency = post(f"{url.rstrip('/')}/score", score_payload(record))
            valid_json += 1
            latencies.append(latency)
            if response.get("score") is not None:
                predicted = float(response["score"])
                predicted_scores.append(predicted)
                errors.append(abs(predicted - float(record["score"])))
            supplied = {item["evidence_id"] for item in record["evidence"]}
            citations = response.get("evidence_ids", [])
            if citations and set(citations).issubset(supplied):
                valid_citations += 1
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            continue
    count = len(records)
    return {
        "model": name, "examples": count,
        "mae": round(statistics.mean(errors), 4) if errors else None,
        "within_one": round(sum(error <= 1 for error in errors) / len(errors), 4) if errors else 0,
        "json_validity": round(valid_json / count, 4) if count else 0,
        "valid_evidence_share": round(valid_citations / count, 4) if count else 0,
        "mean_latency_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "distinct_predicted_scores": len(set(predicted_scores)),
        "score_collapse_detected": (
            len({float(record["score"]) for record in records}) > 1
            and len(set(predicted_scores)) <= 1
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare scorer endpoints on one reviewed test set.")
    parser.add_argument("test_file", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--endpoint", action="append", required=True, metavar="NAME=URL")
    parser.add_argument("--agenticops-url")
    parser.add_argument("--evaluation-id")
    parser.add_argument("--dataset-version")
    args = parser.parse_args()
    records = [item for item in read_jsonl(args.test_file) if item.get("human_checked")]
    if not records:
        raise SystemExit("evaluation requires human-reviewed test records")
    endpoints = [item.split("=", 1) for item in args.endpoint]
    report = {"reviewed_examples": len(records), "results": [evaluate(n, u, records) for n, u in endpoints]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.agenticops_url:
        digest = hashlib.sha256(args.test_file.read_bytes()).hexdigest()[:12]
        evaluation_id = args.evaluation_id or f"scorer-comparison-{digest}"
        flattened_metrics = {
            f"{result['model']}_{metric}": value
            for result in report["results"]
            for metric, value in result.items()
            if metric != "model"
        }
        passed = all(
            result["json_validity"] >= 0.95
            and result["valid_evidence_share"] >= 0.95
            and not result["score_collapse_detected"]
            for result in report["results"]
        )
        post_json(
            f"{args.agenticops_url.rstrip('/')}/evaluations",
            {
                "evaluation_id": evaluation_id,
                "model": "scorer-endpoint-comparison",
                "dataset_version": args.dataset_version or f"sha256:{digest}",
                "metrics": flattened_metrics,
                "passed": passed,
                "notes": f"Compared {len(endpoints)} endpoints on {len(records)} reviewed records.",
            },
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
