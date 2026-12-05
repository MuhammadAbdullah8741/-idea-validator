"""Score-focused prompts and an idea-grouped split for the reviewed-only run."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
VALIDATION_IDEA_IDS = frozenset({
    "hn_50714436", "hn_50714498", "hn_50714593", "hn_50714613",
})
SYSTEM = (
    "Apply the supplied rubric to the idea using only relevant supplied evidence. "
    "Reply with exactly one integer digit from 0 to 5, and nothing else. "
    "Do not count unrelated cards as support."
)


def reviewed_split(records: list[dict]) -> tuple[list[dict], list[dict]]:
    reviewed = [record for record in records if record.get("human_checked") is True]
    train = [record for record in reviewed if record["idea_id"] not in VALIDATION_IDEA_IDS]
    validation = [record for record in reviewed if record["idea_id"] in VALIDATION_IDEA_IDS]
    if not train or not validation:
        raise ValueError("Reviewed train and validation groups must both be nonempty")
    if {record["idea_id"] for record in train} & {
        record["idea_id"] for record in validation
    }:
        raise AssertionError("Idea overlap between train and validation")
    if {int(record["score"]) for record in train} != set(range(6)):
        raise ValueError("Reviewed training set must contain scores 0 through 5")
    return train, validation


def rubric_anchors(dimension: str) -> dict[int, str]:
    source = ROOT / "rubrics" / f"{dimension}.v1.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    if data["dimension"] != dimension:
        raise ValueError(f"Rubric dimension mismatch: {dimension}")
    return {int(key): value for key, value in data["anchors"].items()}


def prompt_and_score(record: dict, tokenizer) -> tuple[str, str]:
    score = float(record["score"])
    if score not in range(6):
        raise ValueError(f"Expected reviewed integer score 0–5: {record['example_id']}")
    idea = record["idea"]
    payload = {
        "dimension": record["dimension"],
        "idea": {key: idea.get(key, "") for key in ("name", "summary", "problem", "customer")},
        "evidence": [
            {"evidence_id": item["evidence_id"], "quote": item["quote"][:160],
             "source": item["source"], "url": item["url"]}
            for item in record["evidence"][:4]
        ],
        "rubric_anchors": rubric_anchors(record["dimension"]),
    }
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)},
    ]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return prompt, str(int(score)) + tokenizer.eos_token


def balanced_training_rows(records: list[dict], tokenizer, per_score: int = 8) -> list[dict]:
    buckets: dict[int, list[dict]] = {score: [] for score in range(6)}
    for record in sorted(records, key=lambda item: item["example_id"]):
        buckets[int(record["score"])].append(record)
    if any(not bucket for bucket in buckets.values()):
        raise ValueError("Cannot balance training rows with a missing score class")
    rows = []
    for index in range(per_score):
        for score in range(6):
            record = buckets[score][index % len(buckets[score])]
            prompt, completion = prompt_and_score(record, tokenizer)
            rows.append({"prompt": prompt, "completion": completion})
    if Counter(row["completion"][0] for row in rows) != Counter(
        {str(score): per_score for score in range(6)}
    ):
        raise AssertionError("Balanced score counts changed")
    return rows
