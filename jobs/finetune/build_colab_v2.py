"""Build the self-contained completion-only TinyLlama Colab experiment."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

from jobs.finetune.build_colab_notebook import code, markdown


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "jobs/finetune/colab_tinyllama_1b_v2.ipynb"
INCLUDED = (
    "jobs/__init__.py",
    "jobs/finetune/__init__.py",
    "jobs/finetune/train_qlora_v2.py",
    "jobs/finetune/sft_v2_format.py",
    "jobs/finetune/datasets/split/train.jsonl",
)


def main() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in INCLUDED:
            archive.write(ROOT / name, name)
    payload = buffer.getvalue()
    encoded = base64.b64encode(payload).decode("ascii")
    digest = hashlib.sha256(payload).hexdigest()
    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {"name": "SCD TinyLlama 1B QLoRA v2 completion-only"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
        },
        "cells": [
            markdown(
                "# SCD scorer v2: completion-only QLoRA\n\n"
                "Train the TinyLlama 1.1B scorer on 216 examples and validate on "
                "24 examples from separate idea groups. The notebook includes the "
                "project data and code. Select a GPU runtime, then choose Runtime > "
                "Run all. On a T4 it uses FP16. Download the resulting adapter ZIP "
                "and send it back for held-out evaluation.\n"
            ),
            code(
                "import torch\n"
                "assert torch.cuda.is_available(), 'Select Runtime > Change runtime type > GPU, then reconnect.'\n"
                "print('GPU:', torch.cuda.get_device_name(0))\n"
                "print('Compute capability:', torch.cuda.get_device_capability(0))\n"
            ),
            code(
                "import base64, hashlib, io, zipfile\n"
                f"payload = base64.b64decode('{encoded}')\n"
                f"assert hashlib.sha256(payload).hexdigest() == '{digest}'\n"
                "with zipfile.ZipFile(io.BytesIO(payload)) as archive:\n"
                "    archive.extractall('/content/scd-project')\n"
                "print('Embedded project files extracted and verified')\n"
            ),
            code(
                "%pip install -q 'transformers>=4.46,<6' 'trl>=0.12,<2' "
                "'peft>=0.13,<1' 'bitsandbytes>=0.43' 'accelerate>=1.0' 'datasets>=3.0,<5'\n"
            ),
            code(
                "%cd /content/scd-project\n"
                "import subprocess\n"
                "subprocess.run(['python', '-m', 'jobs.finetune.train_qlora_v2', "
                "'jobs/finetune/datasets/split/train.jsonl', "
                "'artifacts/scorer-qlora-v2', '--epochs', '2'], check=True)\n"
            ),
            code(
                "import json, pathlib\n"
                "output = pathlib.Path('artifacts/scorer-qlora-v2')\n"
                "metrics = json.loads((output / 'training_metrics.json').read_text())\n"
                "print(json.dumps(metrics, indent=2))\n"
                "print('Adapter files:', sorted(p.name for p in output.iterdir()))\n"
            ),
            code(
                "from google.colab import files\n"
                "import shutil\n"
                "shutil.make_archive('/content/scd-tinyllama-1b-adapter-v2', 'zip', "
                "'artifacts/scorer-qlora-v2')\n"
                "files.download('/content/scd-tinyllama-1b-adapter-v2.zip')\n"
            ),
        ],
    }
    OUTPUT.write_text(json.dumps(notebook, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size} bytes; bundle SHA-256 {digest})")


if __name__ == "__main__":
    main()
