# Retrieval human-review summary

## Scope

- Knowledge base: 1,555 cards.
- Queries reviewed: 20.
- Results reviewed: 100 (five per query).
- Reviewers: M Abdullah and M Umar.
- Labels: Yes, No, or Unsure.
- Exact-intent standard: a result is Yes only when it directly answers the query's user, problem, and workflow; keyword-only overlap is No.

## Independent result labels

| Reviewer | Yes | No | Unsure |
|---|---:|---:|---:|
| M Abdullah | 7 | 83 | 10 |
| M Umar | 6 | 89 | 5 |

## Agreed result labels

| Label | Count |
|---|---:|
| Yes | 6 |
| No | 93 |
| Unsure | 1 |

The single agreed Unsure result was `remote teams lose decisions in chat` rank 1. It combines team chat and agents and mentions agreements, but the supplied snippet does not clearly demonstrate recovery of lost decisions.

## Human relevance metrics

Only agreed Yes labels are treated as relevant. Unsure is not counted as relevant.

| Metric | Human-reviewed value | Earlier interim value |
|---|---:|---:|
| Hit-rate@5 | 0.20 | 0.60 |
| MRR | 0.15 | 0.435 |
| Precision@5 | 0.06 | Not supplied |

Four queries had at least one agreed relevant result: slow CI pipelines, invoice automation, meeting-note/action tracking, and focus tools. The first relevant ranks were 1, 1, 2, and 2 respectively.

## Niche-label review

All 20 expected niches were retained by consensus under the supplied taxonomy. Container vulnerability scanning could be called cybersecurity, invoice automation could be called accounting, and retail inventory alerts could be called retail operations in a broader taxonomy; because those alternatives are not supplied primary niches, `devtools`, `fintech`, and `ecommerce` remain the agreed labels.

## Main finding

Most false positives were caused by isolated lexical overlap such as “groups,” “tools,” “schedule,” “inventory,” “product,” “focus,” or “long” without matching the intended user problem. The large difference between interim and human-reviewed metrics shows that niche-tag or keyword matching alone substantially overestimates practical relevance for this result set.
