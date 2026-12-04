# Graph repair as a quality result (S9, decision 0043)

Generated 2026-12-04 by `src/graph/repair_report.py` from `results/graph/constraints_v1.json`, `data/graph/repairs_v1.jsonl`, `data/graph/repair_sheet_v1.csv` and the dev and test evaluations; do not edit by hand. S9's paired retrieval test could not run on test (analysis plan Section 8); this reports what the files show instead.

## What each constraint found, and how often it was a real error

| Constraint | Meaning | Found | Handled by | Reviewed | Keep | Repair | Drop | Real errors among reviewed [95% CI] |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | a place in India with a point outside India's box | 4 | automatic rule (4 actions) | 0 | 0 | 0 | 0 | n/a |
| C2 | a name that is one entity's alias and another's main label | 138 | automatic rule (144 actions) | 0 | 0 | 0 | 0 | n/a |
| C3 | two entities sharing a main label | 114 | author's budget sheet | 43 | 34 | 9 | 0 | 21% [11%, 35%] |
| C4 | a person born after their death | 1 | author's budget sheet | 0 | 0 | 0 | 0 | n/a |
| C5 | an India entity located in a non-India entity | 10 | author's budget sheet | 7 | 0 | 0 | 7 | 100% [65%, 100%] |

## How far the budget went

The budget of 50 rows covered 50 of 125 violations of C3-C5 (ranked by the documents they touch), and 451 of 486 document links involved (93%). Of the reviewed rows, 32% were real errors (95% CI 21% to 46%).

## Which queries the repairs reached

| Split | Queries | Seeds changed | Query | Scored | PageRank NDCG@10 repaired | Raw |
| --- | --- | --- | --- | --- | --- | --- |
| dev | 48 | 2 | q060 | yes | 0.449 | 0.380 |
| dev | 48 | 2 | q182 | yes | 0.503 | 0.122 |
| dev | | | all scored | 37 | identical on 35 | |
| test | 190 | 1 | q045 | yes | 0.500 | 0.500 |
| test | | | all scored | 158 | identical on 158 | |
