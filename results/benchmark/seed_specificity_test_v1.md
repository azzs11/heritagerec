# Seed specificity: predicting when the graph beats BM25 (test, exploratory)

Generated 2026-12-04 by `src/benchmark/seed_specificity.py`; do not edit by hand. Post hoc (decision 0046): not part of the frozen analysis plan. The rule was fitted on dev on 2026-12-04 and written to `results/benchmark/seed_specificity_rule_v1.json` before it was applied here.

**Rule (from dev):** use the graph's ranking when N1 <= 17 documents, BM25's otherwise and whenever the query has no seeds. N1 / N2 = documents within one / two steps of the seeds.

## Does neighbourhood size predict the graph's advantage?

| Split | Measure | Queries with seeds | Spearman rho, log(1+N) vs graph - BM25 | p |
| --- | --- | --- | --- | --- |
| dev | N1 | 34 | -0.203 | 0.2510 |
| dev | N2 | 34 | +0.035 | 0.8421 |
| test | N1 | 147 | -0.284 | 0.0014 |
| test | N2 | 147 | -0.281 | 0.0012 |

## The router on test (158 scored queries, 32 routed to the graph)

| System | NDCG@10 |
| --- | --- |
| BM25 | 0.446 |
| graph | 0.352 |
| routed | 0.478 |
| ceiling (per-query best) | 0.540 |

| Comparison | Difference [95% CI] | p | p (Holm, 2) |
| --- | --- | --- | --- |
| routed - BM25 | +0.032 [+0.009, +0.058] | 0.0076 | 0.0076 |
| routed - graph | +0.126 [+0.082, +0.170] | 0.0002 | 0.0004 |
