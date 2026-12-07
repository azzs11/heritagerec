# 0048: Which flagged graph violations are real errors, and a better order for the review budget

Date: 6 December 2026. Status: requested by the author (6 Dec 2026); design delegated. Post hoc and exploratory:
outside the frozen analysis plan (Section 8 lists it). Builds on decision 0043.

## Question

Decision 0043 flagged violations of five integrity constraints in the core graph. C3 (two entities sharing a main
label) and C5 (an India entity located in a non-India entity) went to a hand-review budget of 50 rows, ranked by the
documents each touches. About a third of reviewed rows were real errors (`results/graph/repair_quality_v1.md`).
Can cheap, label-free features of a violation tell real errors from false alarms, and how many more errors would a
better order have found within the same budget?

## Options

| Choice | Options | Chosen, and why |
| --- | --- | --- |
| Features | Graph structure only; text only; both; learned embeddings | Both, kept in two named groups (topological, semantic), plus the constraint itself. Each is cheap and readable; embeddings would hide why a row ranks high |
| Model | Logistic regression; shallow tree; gradient boosting; nearest neighbours | Logistic regression (standardised, L2) and a depth-2 tree: both readable at n = 50. Boosting overfits this sample |
| Evaluation | Leave-one-out; repeated stratified 5-fold; a held-out part | Repeated (20x) stratified 5-fold grouped by entity set, so the same entities named in two languages never sit on both sides of a split. AUC and average precision from out-of-fold probabilities, bootstrap intervals over rows |
| Budget comparison | Model order against the order used, random and an oracle | All four, at 10 to 50 rows: errors found and document links covered |

Comparable work: active and budgeted data cleaning ranks candidate errors for a person to check (for example
ActiveClean, Krishnan et al., VLDB 2016; HoloClean, Rekatsinas et al., VLDB 2017, which scores candidate repairs).
This analysis is much smaller: it asks only whether simple features would have reordered one reviewer's queue.

## Limits

- n is small: 50 rows, 16 real errors, one reviewer. Intervals are wide.
- The constraint type is nearly decisive (every C5 row reviewed was an error); the report gives the C3 rows alone as
  well, without the constraint, so the features are not credited with what the constraint already says.
- Labels come from the author alone, with no second reviewer.
- Descriptions, sitelinks and statement counts come from one fetch made after the snapshot (saved untouched).
- The rows reviewed were themselves the top 50 by documents touched, so the simulation reorders those rows only; it
  cannot say what the model would find among the 75 rows nobody reviewed.

## What a larger study would need

More reviewers, with a stated level of expertise and their agreement measured; all violations reviewed (or a
random sample of the unreviewed ones), so the order can be judged on rows the documents-touched rule left out;
and other constraint types, since C5 is too easy and C3 carries most of the question.
