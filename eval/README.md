# Evaluation

Keep retrieval queries, human-labelled verdict cases, recorded model responses, baselines, confusion matrices, and drift reports here. Verdict-tuning cases must never be included in scoring-model training data.

The snapshot contains 1,555 cards from Hacker News, DEV, and Software Engineering
Stack Exchange. The supplied two-member review retained all 20 query-niche labels.
The accepted niche-tag baseline is hit-rate@5 0.60 and MRR 0.435 in
`retrieval_baseline.json`; the original 67-card pilot is archived in
`results/retrieval-baseline-pilot.json`. These tag metrics are distinct from strict
human relevance: only 6 of 100 results were marked relevant, giving hit-rate@5
0.20, MRR 0.15, and precision@5 0.06 in `results/retrieval-human-evaluation.json`.

The live top-five results, separate reviewer copies, consensus copy, structured
labels, and exact search responses are preserved here. Run
`python -m eval.validate_human_review eval` to check the labels against those
responses. See `human-review-provenance.md` for the package origin and fixture limits.

The imported verdict set has 12 consensus labels and a 7/12 M11 agreement with zero
false GO decisions. Its evidence is explicitly synthetic. Re-evaluate with:

```powershell
python -m eval.run_verdict_eval eval/verdict_cases.json eval/results/verdict-evaluation.json --verdict-url http://localhost:8007
```

The separate `real_evidence/` set has five cases citing 17 public sources across
all four verdict classes. At `T_go=70`, agreement is 3/5, with two PIVOT cases
called GO. An isolated `T_go=80` candidate gives 5/5 on the same cases and leaves
the synthetic behavioral suite unchanged; it remains undeployed pending a real
holdout. See `results/verdict-real-evidence-evaluation.json`,
`results/verdict-threshold-candidate-80.json`, and the real-evidence README.

The evaluator rejects malformed cases and refuses to evaluate a set with no human-checked labels.
