"""Check the self-contained score-only Colab notebook before GPU use."""

from __future__ import annotations

import base64
import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from jobs.finetune.build_colab_score_only import OUTPUT, REVIEWED_NAME


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", nargs="?", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.notebook.name == "colab_tinyllama_1b_v4_fresh_track_a.ipynb":
        reviewed_name, expected_count = "jobs/finetune/datasets/reviewed-scoreonly-v4-fresh-train.jsonl", 84
    elif args.notebook.name == "colab_tinyllama_1b_v3_track_a.ipynb":
        reviewed_name, expected_count = "jobs/finetune/datasets/reviewed-scoreonly-v3-train.jsonl", 78
    else:
        reviewed_name, expected_count = REVIEWED_NAME, 49
    notebook = json.loads(args.notebook.read_text(encoding="utf-8"))
    if notebook["nbformat"] != 4 or len(notebook["cells"]) != 5:
        raise ValueError("Unexpected Colab notebook structure")
    extraction = "".join(notebook["cells"][2]["source"])
    match = re.search(r"payload = base64\.b64decode\('([^']+)'\)", extraction)
    checksum = re.search(r"hexdigest\(\) == '([0-9a-f]{64})'", extraction)
    if not match or not checksum:
        raise ValueError("Missing embedded data or checksum")
    payload = base64.b64decode(match.group(1))
    if hashlib.sha256(payload).hexdigest() != checksum.group(1):
        raise ValueError("Embedded bundle checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if archive.testzip() is not None:
            raise ValueError("Embedded ZIP failed integrity check")
        if reviewed_name not in archive.namelist():
            raise ValueError("Reviewed-only training file missing")
        if any(name.endswith("/test.jsonl") for name in archive.namelist()):
            raise ValueError("Held-out test file must not be in training bundle")
        training_code = archive.read("jobs/finetune/train_qlora_score_only.py").decode("utf-8")
        if "warmup_ratio" in training_code:
            raise ValueError("Unsupported SFTConfig warmup_ratio remains in bundle")
        records = [json.loads(line) for line in archive.read(reviewed_name).splitlines()]
    if len(records) != expected_count or not all(record.get("human_checked") is True for record in records):
        raise ValueError("Training bundle contains unchecked labels")
    final_cell = "".join(notebook["cells"][-1]["source"])
    if "metrics_path.is_file()" not in final_cell or "files.download" not in final_cell:
        raise ValueError("Final cell must gate metrics and download on successful training")
    print(json.dumps({
        "notebook": str(args.notebook), "bundle_sha256": checksum.group(1),
        "reviewed_records": len(records), "held_out_test_included": False,
    }, indent=2))


if __name__ == "__main__":
    main()
