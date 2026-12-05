"""Build a self-contained Colab notebook with the validated 1.1B train/test split."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "jobs/finetune/colab_tinyllama_1b.ipynb"
INCLUDED = (
    "jobs/__init__.py",
    "jobs/finetune/__init__.py",
    "jobs/finetune/train_qlora.py",
    "jobs/finetune/datasets/split/train.jsonl",
    "jobs/finetune/datasets/split/test.jsonl",
)


def code(source: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": source.splitlines(keepends=True)}


def markdown(source: str) -> dict:
    return {"cell_type": "markdown", "metadata": {},
            "source": source.splitlines(keepends=True)}


def main() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in INCLUDED:
            archive.write(ROOT / name, name)
    payload = buffer.getvalue()
    encoded = base64.b64encode(payload).decode("ascii")
    digest = hashlib.sha256(payload).hexdigest()
    notebook = {
        "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"colab": {"name": "SCD TinyLlama 1B QLoRA T4 FP16"},
                     "kernelspec": {"name": "python3", "display_name": "Python 3"}},
        "cells": [
            markdown(
                "# SCD scorer training on Colab\n\n"
                "This notebook trains a TinyLlama 1.1B QLoRA adapter on the project's "
                "validated 240-example train split. The 60-example test split is included "
                "for later comparison. Select a GPU runtime before running cells. "
                "The notebook contains the dataset, so no separate file upload is needed. "
                "On T4 it loads and computes in FP16 with FP32 trainable adapters.\n"
            ),
            code(
                "import torch\n"
                "assert torch.cuda.is_available(), 'Select Runtime > Change runtime type > GPU, then reconnect.'\n"
                "print('GPU:', torch.cuda.get_device_name(0))\n"
                "print('Compute capability:', torch.cuda.get_device_capability(0))\n"
                "print('Training precision:', 'BF16' if torch.cuda.get_device_capability(0)[0] >= 8 else 'FP16')\n"
            ),
            code(
                "import base64, hashlib, io, zipfile\n"
                f"payload = base64.b64decode('{encoded}')\n"
                f"assert hashlib.sha256(payload).hexdigest() == '{digest}'\n"
                "with zipfile.ZipFile(io.BytesIO(payload)) as archive:\n"
                "    archive.extractall('/content/scd-project')\n"
                "print('Validated project train/test files extracted')\n"
            ),
            code(
                "%pip install -q 'transformers>=4.46,<6' 'trl>=0.12,<2' "
                "'peft>=0.13,<1' 'bitsandbytes>=0.43' 'accelerate>=1.0' 'datasets>=3.0'\n"
            ),
            code(
                "%cd /content/scd-project\n"
                "import subprocess\n"
                "subprocess.run(['python', '-m', 'jobs.finetune.train_qlora', "
                "'jobs/finetune/datasets/split/train.jsonl', "
                "'artifacts/scorer-qlora', '--epochs', '2'], check=True)\n"
            ),
            code(
                "import json, pathlib\n"
                "metrics = json.loads(pathlib.Path('artifacts/scorer-qlora/training_metrics.json').read_text())\n"
                "print(metrics)\n"
                "print('Adapter files:', [p.name for p in pathlib.Path('artifacts/scorer-qlora').iterdir()])\n"
            ),
            code(
                "from google.colab import files\n"
                "import shutil\n"
                "shutil.make_archive('/content/scd-tinyllama-1b-adapter', 'zip', "
                "'artifacts/scorer-qlora')\n"
                "files.download('/content/scd-tinyllama-1b-adapter.zip')\n"
            ),
        ],
    }
    OUTPUT.write_text(json.dumps(notebook, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size} bytes, embedded bundle SHA-256 {digest})")


if __name__ == "__main__":
    main()
