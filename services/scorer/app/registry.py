from __future__ import annotations

import os
from pathlib import Path

import yaml


class RubricRegistry:
    def __init__(self, directory: str | None = None) -> None:
        self.directory = Path(directory or os.getenv("RUBRICS_DIR", "rubrics"))

    def load(self, version: str) -> dict:
        dimension, _, raw_version = version.partition("@v")
        if not dimension or not raw_version.isdigit():
            raise ValueError("rubric_version must look like demand_pain@v1")
        path = self.directory / f"{dimension}.v{raw_version}.yaml"
        if not path.is_file():
            raise ValueError(f"Unknown rubric version: {version}")
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if payload.get("dimension") != dimension or int(
            payload.get("version", -1)
        ) != int(raw_version):
            raise ValueError(
                "Rubric file metadata does not match its requested version"
            )
        return payload


registry = RubricRegistry()
