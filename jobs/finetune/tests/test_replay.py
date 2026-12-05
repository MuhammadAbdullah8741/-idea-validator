from jobs.replay_run import output_hash


def test_output_hash_ignores_only_declared_volatile_fields() -> None:
    original = {
        "run_id": "run_a", "status": "completed",
        "ideas": [{"idea_id": "idea_a", "title": "Stable"}],
        "trace": [{"ts": "2026-01-01T00:00:00Z", "latency_ms": 20, "agent": "x"}],
    }
    replay = {
        "run_id": "run_b", "status": "completed",
        "ideas": [{"idea_id": "idea_b", "title": "Stable"}],
        "trace": [{"ts": "2027-01-01T00:00:00Z", "latency_ms": 999, "agent": "x"}],
    }
    assert output_hash(original) == output_hash(replay)
    replay["ideas"][0]["title"] = "Changed"
    assert output_hash(original) != output_hash(replay)


def test_functional_hash_ignores_trace_and_usage_but_operational_hash_does_not() -> None:
    original = {"status": "completed", "usage": {"cost_usd": 0.01}, "trace": [{"cache_hit": False}]}
    replay = {"status": "completed", "usage": {"cost_usd": 0.02}, "trace": [{"cache_hit": True}]}
    assert output_hash(original, functional=True) == output_hash(replay, functional=True)
    assert output_hash(original) != output_hash(replay)
