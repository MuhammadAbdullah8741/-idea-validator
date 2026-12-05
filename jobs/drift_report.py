from __future__ import annotations

import argparse
import json
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def get_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def proportions(values: Counter[str]) -> dict[str, float]:
    total = sum(values.values())
    return {
        key: round(value / total, 4) if total else 0
        for key, value in sorted(values.items())
    }


def build_report(
    coverage: dict[str, Any], ideas: list[dict[str, Any]],
    baseline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    verdict_counts = Counter(
        str(item.get("verdict", "UNKNOWN")) for item in ideas
    )
    current_distribution = proportions(verdict_counts)
    alerts: list[dict[str, str]] = []
    if int(coverage.get("cards", 0)) < 1500:
        alerts.append({"severity": "critical", "code": "card_target", "message": "Knowledge Base has fewer than 1,500 cards."})
    if len(coverage.get("sources", {})) < 3:
        alerts.append({"severity": "critical", "code": "source_target", "message": "Knowledge Base has fewer than three source platforms."})
    newest = coverage.get("newest_published_at")
    if newest:
        parsed = datetime.fromisoformat(str(newest).replace("Z", "+00:00"))
        age_days = (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).days
        if age_days > 14:
            alerts.append({"severity": "warning", "code": "stale_data", "message": f"Newest source record is {age_days} days old."})
    shifts: dict[str, float] = {}
    if baseline and baseline.get("verdict_distribution"):
        previous = baseline.get("verdict_distribution", {})
        for verdict in set(previous) | set(current_distribution):
            shifts[verdict] = round(current_distribution.get(verdict, 0) - float(previous.get(verdict, 0)), 4)
            if abs(shifts[verdict]) > 0.2:
                alerts.append({"severity": "warning", "code": "verdict_shift", "message": f"{verdict} share shifted by {shifts[verdict]:+.1%}."})
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "coverage": coverage,
        "verdict_counts": dict(sorted(verdict_counts.items())),
        "verdict_distribution": current_distribution,
        "verdict_shift": shifts,
        "alerts": alerts,
        "baseline_compared": baseline is not None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate coverage, freshness, and verdict drift evidence.")
    parser.add_argument("output", type=Path)
    parser.add_argument("--kb-url", default="http://localhost:8002")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--no-verdicts", action="store_true")
    args = parser.parse_args()
    coverage = get_json(f"{args.kb_url.rstrip('/')}/coverage")
    ideas = [] if args.no_verdicts else get_json(f"{args.api_url.rstrip('/')}/ideas")
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else None
    report = build_report(coverage, ideas, baseline)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
