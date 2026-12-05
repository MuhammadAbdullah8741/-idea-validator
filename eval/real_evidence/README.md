# Source-backed verdict evaluation

The user supplied `human-review-real-evidence-package (2).zip` on 4 December 2026.
SHA-256: `18358d7e22882a3c6c540c577a96a93efb015944fff7162ab98394081f8a7652`.
This directory preserves its original three verdict cases, source records,
independent reviews attributed to M Abdullah and M Umar, and consensus review.
Two additional cases and independent labels supplied by the user on 4 December
2026 have been added. The package's
retrieval review files matched the copies already present in `eval/` byte for byte,
so they were not duplicated here. Reviewer identities are supplied by the package.

Each case cites real public pages for problem reports, competing products, or
technical feasibility. The original 13 URLs and four additional public sources
were checked on 4 December 2026.
These are public reports and documentation, not interviews or proof of market size.
The 2019 remote-team comment is older context. The source records retain the exact
URLs, dates, claims, and evidence IDs.
The two newly added cases use `evidence-draft@v1` dimension scores prepared from
the cited material; the member-supplied verdicts are independent labels for the
ideas, not an endorsement of every draft score.

The five agreed labels are PIVOT, PIVOT, GO, NO-GO, and
INSUFFICIENT_EVIDENCE. Running

```powershell
.venv\Scripts\python.exe -m eval.run_verdict_eval eval\real_evidence\verdict_cases.json eval\results\verdict-real-evidence-evaluation.json --verdict-url http://localhost:8007
```

gives 3/5 agreement at `T_go=70`, with both PIVOT cases called GO. The original
3-case result is archived as `eval/results/verdict-real-evidence-3case.json`.
An isolated `T_go=80` candidate test gives 5/5 agreement on these same five
cases and leaves the 12 synthetic behavioral-case agreement at 7/12. The candidate
is **not deployed**: five cases, with only one GO and one NO-GO, do not provide an
independent real holdout for a final threshold decision. Keep the synthetic suite
separate from the real-source evaluation.
