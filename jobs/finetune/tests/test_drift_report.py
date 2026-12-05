from jobs.drift_report import build_report


def test_drift_report_flags_data_targets_and_distribution_shift() -> None:
    report = build_report(
        {
            "cards": 50, "chunks": 70, "sources": {"hackernews": 50},
            "niches": {}, "oldest_published_at": None, "newest_published_at": None,
        },
        [{"verdict": "GO"}] * 8 + [{"verdict": "NO-GO"}] * 2,
        {"verdict_distribution": {"GO": 0.2, "NO-GO": 0.8}},
    )
    codes = {item["code"] for item in report["alerts"]}
    assert {"card_target", "source_target", "verdict_shift"}.issubset(codes)
    assert report["verdict_distribution"]["GO"] == 0.8
