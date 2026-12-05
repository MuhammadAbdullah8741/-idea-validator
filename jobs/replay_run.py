from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.request
from pathlib import Path
from typing import Any


VOLATILE_FIELDS = {"run_id", "idea_id", "ts", "latency_ms"}
OPERATIONAL_FIELDS = {"trace", "usage"}


def canonical_output(value: Any, *, functional: bool = False) -> Any:
    if isinstance(value, dict):
        return {
            key: canonical_output(item, functional=functional)
            for key, item in sorted(value.items())
            if key not in VOLATILE_FIELDS
            and (not functional or key not in OPERATIONAL_FIELDS)
        }
    if isinstance(value, list):
        return [canonical_output(item, functional=functional) for item in value]
    return value


def output_hash(payload: dict[str, Any], *, functional: bool = False) -> str:
    encoded = json.dumps(
        canonical_output(payload, functional=functional), ensure_ascii=False,
        separators=(",", ":"), sort_keys=True,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def request_json(
    url: str, *, token: str | None = None, payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-AgenticOps-Token"] = token
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url, data=body, headers=headers, method="POST" if body else "GET"
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.load(response)
    if not isinstance(result, dict):
        raise ValueError("endpoint returned a non-object response")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify an encrypted run artifact and optionally execute a controlled replay."
    )
    parser.add_argument("artifact_id")
    parser.add_argument("--agenticops-url", default="http://localhost:8009")
    parser.add_argument("--token", default=os.getenv("AGENTICOPS_TOKEN"))
    parser.add_argument("--workflow-version", default="orchestrator-discover@v1")
    parser.add_argument("--orchestrator-url", default="http://localhost:8004")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.token:
        raise SystemExit("AGENTICOPS_TOKEN or --token is required")
    artifact = request_json(
        f"{args.agenticops_url.rstrip('/')}/artifacts/{args.artifact_id}",
        token=args.token,
    )
    if artifact["workflow_version"] != args.workflow_version:
        raise SystemExit(
            f"workflow version mismatch: artifact={artifact['workflow_version']} "
            f"runtime={args.workflow_version}"
        )
    manifest = {
        "artifact_id": artifact["artifact_id"],
        "content_hash": artifact["content_hash"],
        "workflow": artifact["workflow"],
        "workflow_version": artifact["workflow_version"],
        "source_commit": artifact.get("source_commit"),
        "original_operational_hash": output_hash(artifact["output_payload"]),
        "original_functional_hash": output_hash(
            artifact["output_payload"], functional=True
        ),
        "executed": False,
    }
    if args.execute:
        input_payload = artifact["input_payload"]
        if input_payload.get("approval_decision") is not None:
            raise SystemExit(
                "approval-transition artifacts are verification-only; replay the initial attempt artifact"
            )
        replay = request_json(
            f"{args.orchestrator_url.rstrip('/')}/discover",
            payload=input_payload["request"],
        )
        replay_operational_hash = output_hash(replay)
        replay_functional_hash = output_hash(replay, functional=True)
        manifest.update(
            executed=True,
            replay_run_id=replay.get("run_id"),
            replay_operational_hash=replay_operational_hash,
            replay_functional_hash=replay_functional_hash,
            operational_drift=(
                replay_operational_hash != manifest["original_operational_hash"]
            ),
            functional_drift=(
                replay_functional_hash != manifest["original_functional_hash"]
            ),
        )
    rendered = json.dumps(manifest, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 2 if manifest.get("functional_drift") else 0


if __name__ == "__main__":
    raise SystemExit(main())
