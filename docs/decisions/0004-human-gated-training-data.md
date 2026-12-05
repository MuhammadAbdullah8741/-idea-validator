# ADR 0004: Human-gated scorer training data

## Status

Accepted

## Context

The scorer needs enough examples for supervised fine-tuning, but labels drafted by the current rule scorer are synthetic. Treating those labels as human-reviewed would make evaluation circular and academically misleading. Random row splitting would also leak the same startup idea across train and test because each idea produces six dimension records.

## Decision

All generated records begin with `human_checked=false`. A review operation records the reviewer's name and UTC timestamp and may correct score, confidence, and reason. Training readiness requires at least 300 examples, 60 reviewed examples, coverage of all dimensions and score levels, valid evidence citations, and exclusion of rubric-tuning ideas. Train/test splitting is grouped by stable `idea_id`.

Model comparison uses only reviewed test records and reports label error, output validity, citation validity, and latency. Provider billing data remains the source for cost.

## Consequences

The repository contains a complete, reproducible pipeline but cannot honestly claim a trained model until reviewers create the required evidence. Collecting and reviewing data is now a visible project milestone rather than a hidden implementation detail.
