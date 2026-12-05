from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .models import ScoreRequest, ScoreResponse


def extract_json(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("model output did not contain a JSON object")


class ModelRuntime:
    def __init__(self, model_path: str | None = None) -> None:
        self.model_path = model_path or os.getenv("MODEL_PATH")
        self.model: Any | None = None
        self.tokenizer: Any | None = None
        self.load_error: str | None = None

    @property
    def configured(self) -> bool:
        return bool(self.model_path)

    @property
    def loaded(self) -> bool:
        return self.model is not None and self.tokenizer is not None

    def load(self) -> None:
        if self.loaded:
            return
        if not self.model_path:
            raise RuntimeError("MODEL_PATH is not configured")
        if not Path(self.model_path).exists():
            raise RuntimeError(f"model adapter does not exist: {self.model_path}")
        try:
            import torch
            from peft import AutoPeftModelForCausalLM
            from transformers import AutoTokenizer

            self.tokenizer = AutoTokenizer.from_pretrained(self.model_path)
            if torch.cuda.is_available():
                model_dtype = (
                    torch.bfloat16 if torch.cuda.get_device_capability()[0] >= 8
                    else torch.float16
                )
            else:
                model_dtype = torch.float32
            self.model = AutoPeftModelForCausalLM.from_pretrained(
                self.model_path,
                torch_dtype=model_dtype,
                device_map="auto",
            )
            self.model.eval()
            self.load_error = None
        except Exception as exc:
            self.load_error = str(exc)
            raise RuntimeError(f"unable to load model: {exc}") from exc

    def prompt(self, request: ScoreRequest) -> list[dict[str, str]]:
        payload = request.model_dump(mode="json")
        return [
            {
                "role": "system",
                "content": "Score one startup idea dimension. Return only valid JSON and cite only supplied evidence IDs.",
            },
            {"role": "user", "content": json.dumps(payload, sort_keys=True)},
        ]

    def generate(self, request: ScoreRequest) -> str:
        self.load()
        rendered = self.tokenizer.apply_chat_template(
            self.prompt(request), tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(rendered, return_tensors="pt").to(self.model.device)
        outputs = self.model.generate(
            **inputs, max_new_tokens=384, do_sample=False,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        new_tokens = outputs[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(new_tokens, skip_special_tokens=True)

    def score(self, request: ScoreRequest) -> ScoreResponse:
        if not request.evidence:
            return ScoreResponse(
                dimension=request.dimension, score=None, confidence=0, evidence_ids=[],
                reason="The model abstained because no evidence was supplied.",
                rubric_version=request.rubric_version,
                model=f"qlora:{self.model_path or 'unconfigured'}", abstained=True,
            )
        try:
            payload = extract_json(self.generate(request))
            payload.update(
                dimension=request.dimension,
                rubric_version=request.rubric_version,
                model=f"qlora:{Path(self.model_path or 'unknown').name}",
                fallback_used=False,
            )
            result = ScoreResponse.model_validate(payload)
        except (ValueError, ValidationError) as exc:
            raise ValueError(f"invalid model response: {exc}") from exc
        supplied = {item.evidence_id for item in request.evidence}
        if not result.evidence_ids or not set(result.evidence_ids).issubset(supplied):
            raise ValueError("model cited an unknown or empty evidence ID set")
        return result
