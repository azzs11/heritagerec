# Which flagged violations are real errors? (repair difficulty)

**Post hoc and exploratory; outside the frozen analysis plan.**

Generated 2026-12-06 at commit `59f0250` by `src/graph/repair_difficulty.py` (decision 0048); do not edit by hand.

The sample is small: 50 reviewed rows (48 entity sets), 16 real errors, one reviewer. C3: 9 errors in 43 rows; C5: 7 in 7. Every interval below is wide for that reason. Probabilities are out-of-fold (stratified 5-fold grouped by entity set, 20 repeats).

## Can cheap features tell real errors apart?

| Score | AUC [95% CI] | Average precision [95% CI] |
| --- | --- | --- |
| Logistic regression (all features) | 0.93 [0.83, 0.99] | 0.76 [0.54, 0.99] |
| Decision tree, depth 2 (all features) | 0.87 [0.71, 1.00] | 0.89 [0.73, 1.00] |
| Documents touched (the order used) | 0.66 [0.48, 0.82] | 0.49 [0.30, 0.75] |
| Constraint only (C5 or not) | 0.72 [0.59, 0.85] | 0.62 [0.39, 0.79] |
| Logistic regression, C3 rows only, without the constraint | 0.91 [0.80, 0.99] | 0.60 [0.36, 0.97] |
| Documents touched, C3 rows only | 0.69 [0.43, 0.89] | 0.39 [0.18, 0.75] |

## Errors found within a budget (ordering by the logistic model)

| Rows | Documents touched | Model | Random, mean [95%] | Oracle | Documents covered: used / model |
| --- | --- | --- | --- | --- | --- |
| 10 | 7 | 8 | 3.2 [1, 6] | 10 | 308 / 218 |
| 20 | 9 | 14 | 6.3 [3, 9] | 16 | 361 / 329 |
| 30 | 10 | 16 | 9.6 [6, 13] | 16 | 399 / 375 |
| 40 | 13 | 16 | 12.8 [10, 15] | 16 | 429 / 423 |
| 50 | 16 | 16 | 16.0 [16, 16] | 16 | 451 / 451 |

![Errors found against budget](../../docs/figures/repair_budget_curve_v1.svg)

At 50 rows every ordering has reviewed the same rows, so the counts meet; the question is how early the errors come.

## Which features carry the signal

Standardised logistic coefficients fitted on all rows, with bootstrap intervals (positive: more likely a real error).

| Feature | Coefficient [95% CI] |
| --- | --- |
| label_similarity | -2.15 [-2.37, -1.33] |
| hi_kn_labels | +0.71 [0.31, 1.01] |
| share_parent | +0.57 [0.00, 0.93] |
| statements_min | -0.43 [-0.68, 0.19] |
| types_agree | -0.43 [-1.09, 0.08] |
| n2_max | +0.42 [-0.22, 0.93] |
| n1_min | +0.33 [-0.18, 0.57] |
| deg_min | +0.32 [-0.18, 0.56] |
| sitelinks_min | -0.27 [-0.60, 0.40] |
| is_c5 | +0.27 [0.04, 0.67] |
| overlap | -0.19 [-0.44, 0.26] |
| deg_max | +0.19 [-0.12, 0.64] |
| n1_max | +0.15 [-0.14, 0.66] |
| path | -0.15 [-0.74, 0.35] |
| n2_min | -0.09 [-0.41, 0.28] |
| documents | +0.08 [-0.20, 0.50] |

Constant across the rows, so uninformative here: en_descriptions.

Decision tree (depth 2, all rows):

```
|--- label_similarity <= 0.71
|   |--- class: 1
|--- label_similarity >  0.71
|   |--- documents <= 5.50
|   |   |--- class: 0
|   |--- documents >  5.50
|   |   |--- class: 0
```

## Worked examples

| Rank | Row | Constraint | Entities | Labels | Decision | Probability |
| --- | --- | --- | --- | --- | --- | --- |
| highest | r005 | C5 | Q4629 Q891827 | Surat / | drop | 1.00 |
| highest | r001 | C3 | Q1180 Q66278313 | Jammu and Kashmir / Jammu and Kashmir | keep | 1.00 |
| highest | r002 | C3 | Q1180 Q66278313 | Jammu and Kashmir / Jammu and Kashmir | keep | 1.00 |
| lowest | r046 | C3 | Q13119866 Q6749619 | Manikgad / Manikgad | keep | 0.01 |
| lowest | r030 | C3 | Q114120722 Q114197325 Q114257959 | Ranjit Vilas Palace / Ranjit Vilas Palace / Ranjit Vilas Palace | keep | 0.01 |
| lowest | r045 | C3 | Q113560234 Q38251357 | Ratnagiri Fort / Ratnagiri Fort | keep | 0.01 |
