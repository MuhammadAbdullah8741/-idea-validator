"""Verify a Colab adapter archive and import its final inference files."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import zipfile
from pathlib import Path


REQUIRED = (
    "adapter_config.json", "adapter_model.safetensors", "tokenizer.json",
    "tokenizer_config.json", "training_metrics.json",
)
OPTIONAL = ("chat_template.jinja", "README.md")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.archive) as source:
        if source.testzip() is not None:
            raise ValueError("Adapter archive failed ZIP integrity check")
        names = set(source.namelist())
        missing = set(REQUIRED) - names
        if missing:
            raise ValueError(f"Missing final adapter files: {sorted(missing)}")
        config = json.loads(source.read("adapter_config.json"))
        metrics = json.loads(source.read("training_metrics.json"))
        if config.get("base_model_name_or_path") != "TinyLlama/TinyLlama-1.1B-Chat-v1.0":
            raise ValueError("Unexpected base model in adapter config")
        if float(metrics.get("epoch", 0)) < 2 or not math.isfinite(float(metrics.get("train_loss", math.nan))):
            raise ValueError("Training did not complete two epochs with finite loss")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name in (*REQUIRED, *OPTIONAL):
            if name in names:
                (args.output_dir / name).write_bytes(source.read(name))
    manifest = {
        "source_archive": str(args.archive),
        "source_sha256": sha256(args.archive),
        "adapter_sha256": sha256(args.output_dir / "adapter_model.safetensors"),
        "base_model": config["base_model_name_or_path"],
        "epochs": metrics["epoch"],
        "train_loss": metrics["train_loss"],
        "train_runtime_seconds": metrics["train_runtime"],
        "validation_status": "adapter imported; held-out model evaluation pending",
    }
    (args.output_dir / "import_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
