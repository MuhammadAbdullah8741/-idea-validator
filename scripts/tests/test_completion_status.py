import json
import sqlite3
from pathlib import Path

from scripts.completion_status import build_status


def test_status_reports_objective_counts(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    with sqlite3.connect(data / "kb.db") as connection:
        connection.execute("CREATE TABLE kb_cards (source TEXT)")
        connection.executemany(
            "INSERT INTO kb_cards(source) VALUES (?)",
            [("one",), ("two",), ("three",)],
        )
    dataset = tmp_path / "jobs" / "finetune" / "datasets"
    dataset.mkdir(parents=True)
    (dataset / "drafts.jsonl").write_text(
        json.dumps({"score": 2, "human_checked": False}) + "\n",
        encoding="utf-8",
    )
    gates = {gate.name: gate for gate in build_status(tmp_path)}
    assert "3/1500 cards" in gates["Corpus"].evidence
    assert gates["Corpus"].complete is False
    assert "1/300 examples" in gates["Human-reviewed scorer data"].evidence


def test_real_source_gate_requires_all_verdict_classes(tmp_path: Path) -> None:
    cases_dir = tmp_path / "eval" / "real_evidence"
    cases_dir.mkdir(parents=True)
    result = tmp_path / "eval" / "results" / "verdict-real-evidence-evaluation.json"
    result.parent.mkdir(parents=True)
    result.write_text("{}", encoding="utf-8")
    cases = [{"human_checked": True, "human_verdict": label} for label in ("GO", "PIVOT")]
    (cases_dir / "verdict_cases.json").write_text(json.dumps(cases), encoding="utf-8")
    gate = next(g for g in build_status(tmp_path) if g.name == "Real-source verdict evaluation")
    assert not gate.complete
    assert "NO-GO" in gate.evidence

    cases.extend({"human_checked": True, "human_verdict": label}
                 for label in ("NO-GO", "INSUFFICIENT_EVIDENCE"))
    (cases_dir / "verdict_cases.json").write_text(json.dumps(cases), encoding="utf-8")
    gate = next(g for g in build_status(tmp_path) if g.name == "Real-source verdict evaluation")
    assert gate.complete
