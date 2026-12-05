from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request


def get_json(url: str) -> dict | list:
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.load(response)


def main() -> None:
    endpoints = {
        "api": f"{os.getenv('API_URL', 'http://api:8000').rstrip('/')}/ready",
        "kb": f"{os.getenv('KB_URL', 'http://kb:8002').rstrip('/')}/coverage",
        "agenticops": f"{os.getenv('AGENTICOPS_URL', 'http://agenticops:8009').rstrip('/')}/metrics.json",
    }
    results = {name: get_json(url) for name, url in endpoints.items()}
    coverage = results["kb"]
    failures = []
    if coverage.get("cards", 0) < 1:
        failures.append("Knowledge Base is empty")
    if results["api"].get("status") != "ready":
        failures.append("API is not ready")
    report = {"passed": not failures, "failures": failures, "results": results}
    print(json.dumps(report, separators=(",", ":")))
    if failures:
        raise SystemExit(1)
    subprocess.run([sys.executable, "eval/run_retrieval_eval.py",
                    "--kb-url", os.getenv("KB_URL", "http://kb:8002"),
                    "--baseline", "eval/retrieval_baseline.json"], check=True)


if __name__ == "__main__":
    main()
