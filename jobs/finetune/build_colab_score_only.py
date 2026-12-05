"""Build a self-contained reviewed-only score-focused Colab notebook."""

from __future__ import annotations

import base64
import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

from jobs.finetune.build_colab_notebook import code, markdown


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "jobs/finetune/colab_tinyllama_1b_v2_scoreonly.ipynb"
INCLUDED = (
    "jobs/__init__.py",
    "jobs/finetune/__init__.py",
    "jobs/finetune/train_qlora_score_only.py",
    "jobs/finetune/score_only_format.py",
    *(f"rubrics/{dimension}.v1.yaml" for dimension in (
        "demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"
    )),
)
REVIEWED_SOURCE = ROOT / "jobs/finetune/datasets/split/train.jsonl"
REVIEWED_NAME = "jobs/finetune/datasets/reviewed-scoreonly-train.jsonl"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--track-a", action="store_true", help="Build the 78-row Track A v3 experiment")
    modes.add_argument("--fresh", action="store_true", help="Build the 84-row fresh Track A v4 experiment")
    args = parser.parse_args()
    if args.fresh:
        output = ROOT / "jobs/finetune/colab_tinyllama_1b_v4_fresh_track_a.ipynb"
        source = ROOT / "jobs/finetune/datasets/reviewed-scoreonly-v4-fresh-train.jsonl"
        reviewed_name = "jobs/finetune/datasets/reviewed-scoreonly-v4-fresh-train.jsonl"
        expected, unique_train, balanced_count = 84, 73, 108
        adapter_dir, version, per_score = "artifacts/scorer-qlora-v4-fresh-track-a", "reviewed-score-only-v4-fresh-track-a", 18
    elif args.track_a:
        output = ROOT / "jobs/finetune/colab_tinyllama_1b_v3_track_a.ipynb"
        source = ROOT / "jobs/finetune/datasets/reviewed-scoreonly-v3-train.jsonl"
        reviewed_name = "jobs/finetune/datasets/reviewed-scoreonly-v3-train.jsonl"
        expected, unique_train, balanced_count = 78, 67, 108
        adapter_dir, version, per_score = "artifacts/scorer-qlora-v3-track-a", "reviewed-score-only-v3-track-a", 18
    else:
        output, source, reviewed_name = OUTPUT, REVIEWED_SOURCE, REVIEWED_NAME
        expected, unique_train, balanced_count = 49, 38, 48
        adapter_dir, version, per_score = "artifacts/scorer-qlora-v2-scoreonly", "reviewed-score-only-v2.1", 8
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in INCLUDED:
            archive.write(ROOT / name, name)
        reviewed = [
            line for line in source.read_text(encoding="utf-8").splitlines()
            if line.strip() and json.loads(line).get("human_checked") is True
        ]
        if len(reviewed) != expected:
            raise ValueError(f"Expected {expected} reviewed pre-test rows, got {len(reviewed)}")
        archive.writestr(reviewed_name, "\n".join(reviewed) + "\n")
    payload = buffer.getvalue()
    encoded = base64.b64encode(payload).decode("ascii")
    digest = hashlib.sha256(payload).hexdigest()
    notebook = {
        "nbformat": 4, "nbformat_minor": 5,
        "metadata": {
            "colab": {"name": f"SCD TinyLlama 1B {version}"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
        },
        "cells": [
            markdown(
                f"# SCD scorer {version}: reviewed-only score experiment\n\n"
                f"This experiment uses {unique_train} unique user-confirmed training examples, "
                f"balanced to {balanced_count} score-only rows, and 11 separate-idea validation "
                "examples. The original 60-example held-out test set is untouched. "
                "Select a T4 GPU runtime and choose Runtime > Run all. The notebook "
                "contains its training data and code. Validation predictions will "
                "show whether scores vary before the adapter is downloaded.\n"
            ),
            code(
                "import torch\n"
                "assert torch.cuda.is_available(), 'Select Runtime > Change runtime type > GPU, then reconnect.'\n"
                "print('GPU:', torch.cuda.get_device_name(0))\n"
            ),
            code(
                "import base64, hashlib, io, zipfile\n"
                f"payload = base64.b64decode('{encoded}')\n"
                f"assert hashlib.sha256(payload).hexdigest() == '{digest}'\n"
                "with zipfile.ZipFile(io.BytesIO(payload)) as archive:\n"
                "    assert archive.testzip() is None\n"
                "    archive.extractall('/content/scd-project')\n"
                "print('Embedded reviewed data and rubric files verified')\n"
            ),
            code(
                "%pip install -q 'transformers>=4.46,<6' 'trl>=0.12,<2' "
                "'peft>=0.13,<1' 'bitsandbytes>=0.43' 'accelerate>=1.0' "
                "'datasets>=3.0,<5' 'pyyaml>=6'\n"
            ),
            code(
                "%cd /content/scd-project\n"
                "import collections, pathlib, subprocess\n"
                "command = ['python', '-u', '-m', 'jobs.finetune.train_qlora_score_only', "
                f"'{reviewed_name}', "
                f"'{adapter_dir}', '--per-score', '{per_score}', "
                f"'--training-version', '{version}']\n"
                "log_path = pathlib.Path('artifacts/score-only-training.log')\n"
                "log_path.parent.mkdir(parents=True, exist_ok=True)\n"
                "tail = collections.deque(maxlen=80)\n"
                "with subprocess.Popen(command, stdout=subprocess.PIPE, "
                "stderr=subprocess.STDOUT, text=True, bufsize=1) as process, "
                "log_path.open('w', encoding='utf-8') as log:\n"
                "    for line in process.stdout:\n"
                "        print(line, end='', flush=True)\n"
                "        log.write(line)\n"
                "        tail.append(line)\n"
                "    return_code = process.wait()\n"
                "if return_code:\n"
                "    print('\\nTRAINING FAILED — LAST LOG LINES:')\n"
                "    print(''.join(tail))\n"
                "    raise RuntimeError(f'Training failed (exit {return_code}); "
                "full log: {log_path}')\n"
                "import json\n"
                f"output = pathlib.Path('{adapter_dir}')\n"
                "metrics_path = output / 'training_metrics.json'\n"
                "if not metrics_path.is_file():\n"
                "    raise RuntimeError(f'Training exited successfully but metrics missing: {metrics_path}')\n"
                "metrics = json.loads(metrics_path.read_text())\n"
                "for key in ['train_loss', 'eval_loss', 'reviewed_train_examples', "
                "'reviewed_validation_examples', 'validation_parse_rate', "
                "'validation_exact_accuracy', 'validation_distinct_predicted_scores']:\n"
                "    print(key, metrics.get(key))\n"
                "print('Predictions:', metrics['validation_predictions'])\n"
                "if metrics.get('validation_generation_error'):\n"
                "    print('Validation generation error:', metrics['validation_generation_error'])\n"
                "if metrics['validation_distinct_predicted_scores'] <= 1:\n"
                "    print('WARNING: constant-score validation failure; do not deploy this adapter.')\n"
                "from google.colab import files\n"
                "import shutil\n"
                f"shutil.make_archive('/content/scd-tinyllama-1b-adapter-{version}', "
                f"'zip', '{adapter_dir}')\n"
                f"files.download('/content/scd-tinyllama-1b-adapter-{version}.zip')\n"
            ),
        ],
    }
    output.write_text(json.dumps(notebook, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {output} ({output.stat().st_size} bytes; bundle SHA-256 {digest})")


if __name__ == "__main__":
    main()
