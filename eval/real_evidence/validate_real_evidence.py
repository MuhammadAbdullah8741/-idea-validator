"""Validate the structure and traceability of the source-backed verdict set."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from eval.cases import validate_cases


def main() -> None:
    folder = Path(__file__).resolve().parent
    cases = json.loads((folder / "verdict_cases.json").read_text(encoding="utf-8"))
    records = json.loads((folder / "real_evidence_records.json").read_text(encoding="utf-8"))
    validate_cases(cases)
    by_case = {entry["case_id"]: entry for entry in records}
    assert len(by_case) == len(records) == len(cases)
    assert {case["case_id"] for case in cases} == set(by_case)
    total_sources = 0
    for case in cases:
        sources = by_case[case["case_id"]]["sources"]
        ids = [source["evidence_id"] for source in sources]
        urls = [source["url"] for source in sources]
        assert len(ids) == len(set(ids))
        assert len(urls) == len(set(urls))
        assert all(urlparse(url).scheme == "https" and urlparse(url).netloc for url in urls)
        assert all(source["relevant_text"].strip() and source["claim"].strip() for source in sources)
        assert case["validation"]["gates"]["independent_sources"] == len(sources)
        assert case["validation"]["gates"]["platforms"] == len({s["platform"] for s in sources})
        for score in case["validation"]["scores"]:
            assert set(score["evidence_ids"]) <= set(ids)
            if not score["evidence_ids"]:
                assert score["confidence"] <= 0.5
        assert case["human_checked"]
        total_sources += len(sources)
    print(json.dumps({
        "cases": len(cases),
        "sources": total_sources,
        "human_labels": dict(Counter(case["human_verdict"] for case in cases)),
        "source_records_valid": True,
    }, indent=2))


if __name__ == "__main__":
    main()
