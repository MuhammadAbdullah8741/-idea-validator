# Human review import

The user supplied `human-review-complete-package.zip` on 4 December 2026.
Its SHA-256 digest was
`f4efcad5ac6ee08709bf4eeabeb35fcb6371a7f5ffc828f67d58f621e6509bf7`.
The package contained separate records attributed to M Abdullah and M Umar,
consensus records, 12 verdict cases, and reviews of 20 queries and 100 results.
The reviewer identities and the act of human review are supplied by the package;
they cannot be independently authenticated from the files alone.

`python -m eval.validate_human_review eval` verifies the package data against the
saved live search responses: query order, card and evidence IDs, quotes, ranks,
independent labels, consensus labels, and verdict-case evidence references.
The provided PowerShell command file was inspected but not executed. Agreed verdict
labels were applied with the project's `eval.label_verdict_case` CLI.

All evidence statements for the verdict cases are explicitly marked
`synthetic_evaluation_fixture`. They are test inputs, not real interviews, pilots,
or proof of market demand. The separate source records and consensus decisions are
preserved in this directory. The live system evaluation results are in
`results/verdict-evaluation.json` and `results/retrieval-human-evaluation.json`.
