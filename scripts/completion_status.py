from __future__ import annotations

import argparse
import json
import sqlite3
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


REQUIRED_LEVELS = {0, 1, 2, 3, 4, 5}
EVIDENCE_FILES = (
    "dashboard.png",
    "evaluation-job.log",
    "hpa.png",
    "network-policy.txt",
    "persistence.png",
    "rollback.png",
    "rollout.png",
)


@dataclass(frozen=True)
class Gate:
    name: str
    complete: bool
    evidence: str
    next_step: str


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def corpus_counts(database: Path) -> tuple[int, dict[str, int]]:
    if not database.exists():
        return 0, {}
    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT source, COUNT(*) FROM kb_cards GROUP BY source"
        ).fetchall()
    sources = {str(source): int(count) for source, count in rows}
    return sum(sources.values()), sources


def live_corpus_counts(url: str) -> tuple[int, dict[str, int]] | None:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/coverage", timeout=3) as response:
            payload = json.load(response)
    except (OSError, urllib.error.URLError, ValueError):
        return None
    sources = {str(key): int(value) for key, value in payload.get("sources", {}).items()}
    return int(payload.get("cards", sum(sources.values()))), sources


def build_status(
    root: Path, coverage: tuple[int, dict[str, int]] | None = None
) -> list[Gate]:
    card_count, sources = coverage or corpus_counts(root / "data" / "kb.db")
    corpus_ok = card_count >= 1500 and len(sources) >= 3
    dataset_path = root / "jobs" / "finetune" / "datasets" / "reviewed.jsonl"
    if not dataset_path.exists():
        dataset_path = root / "jobs" / "finetune" / "datasets" / "drafts.jsonl"
    records = read_jsonl(dataset_path)
    reviewed = [item for item in records if item.get("human_checked")]
    levels = {round(float(item["score"])) for item in records if "score" in item}
    training_data_ok = (
        len(records) >= 300
        and len(reviewed) >= 60
        and REQUIRED_LEVELS.issubset(levels)
    )
    cases_path = root / "eval" / "verdict_cases.json"
    verdict_cases = json.loads(cases_path.read_text(encoding="utf-8")) if cases_path.exists() else []
    checked_cases = [item for item in verdict_cases if item.get("human_checked")]
    verdict_result = root / "eval" / "results" / "verdict-evaluation.json"
    real_path = root / "eval" / "real_evidence" / "verdict_cases.json"
    real_cases = json.loads(real_path.read_text(encoding="utf-8")) if real_path.exists() else []
    checked_real = [item for item in real_cases if item.get("human_checked")]
    real_labels = {str(item.get("human_verdict")) for item in checked_real}
    required_verdicts = {"GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"}
    real_result = root / "eval" / "results" / "verdict-real-evidence-evaluation.json"
    adapter = root / "artifacts" / "scorer-qlora" / "adapter_config.json"
    score_only_adapter = root / "artifacts" / "scorer-qlora-v2-scoreonly" / "adapter_config.json"
    local_score_comparison = root / "artifacts" / "scoreonly-v2-1-heldout.json"
    model_comparison = root / "artifacts" / "evaluation.json"
    evidence_dir = root / "docs" / "evidence"
    missing_evidence = [name for name in EVIDENCE_FILES if not (evidence_dir / name).exists()]
    final_report = root / "docs" / "Idea_Validator_Final_Report.pdf"
    return [
        Gate(
            "Corpus",
            corpus_ok,
            f"{card_count}/1500 cards; {len(sources)}/3 sources: {sources}",
            "Run the paginated scouts until both targets are met.",
        ),
        Gate(
            "Human-reviewed scorer data",
            training_data_ok,
            f"{len(records)}/300 examples; {len(reviewed)}/60 reviewed; levels={sorted(levels)}",
            "Review the queue, merge it, and rerun validate_dataset.",
        ),
        Gate(
            "Human verdict evaluation",
            bool(checked_cases) and verdict_result.exists(),
            f"{len(checked_cases)} synthetic-fixture cases; result file={verdict_result.exists()}",
            "Label independent cases and run eval.run_verdict_eval.",
        ),
        Gate(
            "Real-source verdict evaluation",
            real_result.exists() and required_verdicts.issubset(real_labels),
            f"{len(checked_real)} checked cases; labels={sorted(real_labels)}; "
            f"missing={sorted(required_verdicts - real_labels)}; result file={real_result.exists()}",
            "Add source-backed NO-GO and thin-evidence cases, then rerun the verdict evaluation.",
        ),
        Gate(
            "QLoRA adapter and three-model comparison",
            adapter.exists() and model_comparison.exists(),
            f"v1 adapter={adapter.exists()}; v2.1 score-only adapter={score_only_adapter.exists()}; "
            f"local held-out comparison={local_score_comparison.exists()}; "
            f"base/tuned/hosted comparison={model_comparison.exists()}",
            "Provide a scorer-compatible hosted endpoint and billing data; compare all three "
            "on the same held-out set. Keep the poor-quality local adapters undeployed.",
        ),
        Gate(
            "Kubernetes demonstration evidence",
            not missing_evidence,
            "missing: " + (", ".join(missing_evidence) if missing_evidence else "none"),
            "Deploy to the final cluster and capture the named evidence files.",
        ),
        Gate(
            "Final report",
            final_report.exists(),
            f"final report exists={final_report.exists()}",
            "Replace draft measurements, rebuild, review, and save the final report filename.",
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Report objective project completion gates.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--kb-url", default="http://localhost:8002")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    coverage = live_corpus_counts(args.kb_url)
    gates = build_status(args.root.resolve(), coverage)
    if args.json:
        print(json.dumps([asdict(gate) for gate in gates], indent=2))
    else:
        for gate in gates:
            marker = "PASS" if gate.complete else "TODO"
            print(f"[{marker}] {gate.name}")
            print(f"       {gate.evidence}")
            if not gate.complete:
                print(f"       Next: {gate.next_step}")
    raise SystemExit(0 if all(gate.complete for gate in gates) else 1)


if __name__ == "__main__":
    main()
