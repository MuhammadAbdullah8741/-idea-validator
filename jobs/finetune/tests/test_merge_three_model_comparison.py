import json

import pytest

from jobs.finetune.merge_three_model_comparison import merge


def test_merge_rejects_incomplete_hosted_run(tmp_path) -> None:
    test_file = tmp_path / "test.jsonl"
    test_file.write_text(json.dumps({"example_id": "one", "human_checked": True}) + "\n")
    local_file = tmp_path / "local.json"
    local_file.write_text(json.dumps({
        "prompt_format": "compact four-evidence, 160-character quotes; identical for both models",
        "max_new_tokens": 192,
        "results": [{"model": "base"}, {"model": "finetuned"}],
        "details": [{"model": "base", "example_id": "one"},
                    {"model": "finetuned", "example_id": "one"}],
    }))
    hosted_file = tmp_path / "hosted.json"
    hosted_file.write_text(json.dumps({
        "prompt_format": "compact-v1", "max_output_tokens": 192,
        "reviewed_examples": 1, "details": [],
    }))
    with pytest.raises(ValueError, match="complete reviewed set"):
        merge(test_file, local_file, hosted_file)
