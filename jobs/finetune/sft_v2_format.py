"""Compact, completion-only scorer examples for the second QLoRA experiment."""

from __future__ import annotations

import json


SYSTEM_PROMPT = (
    "Score one startup idea dimension using only the supplied evidence. "
    "Return exactly one JSON object with dimension, score, confidence, evidence_ids, "
    "reason, rubric_version, and abstained. Score is 0 to 5; confidence is 0 to 1. "
    "Do not confuse score with confidence. Cite only supplied evidence IDs."
)


def prompt_and_answer(record: dict, tokenizer) -> tuple[str, str]:
    evidence = [
        {
            "evidence_id": item["evidence_id"],
            "quote": item["quote"][:160],
            "source": item["source"],
            "url": item["url"],
        }
        for item in record["evidence"][:4]
    ]
    allowed = {item["evidence_id"] for item in evidence}
    payload = {
        "dimension": record["dimension"],
        "idea": record["idea"],
        "profile": record.get("profile", {}),
        "evidence": evidence,
        "features": record.get("features", {}),
        "rubric_version": record["rubric_version"],
    }
    answer = {
        "dimension": record["dimension"],
        "score": record["score"],
        "confidence": record["confidence"],
        "evidence_ids": [value for value in record["evidence_ids"] if value in allowed],
        "reason": record["reason"],
        "rubric_version": record["rubric_version"],
        "abstained": False,
    }
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)},
    ]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    completion = json.dumps(answer, ensure_ascii=False, separators=(",", ":")) + tokenizer.eos_token
    return prompt, completion
