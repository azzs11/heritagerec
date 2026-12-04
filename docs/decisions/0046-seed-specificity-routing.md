# 0046: Seed specificity as a predictor of when the graph helps, and a router built on it

Date: 4 December 2026. Status: accepted by the author (4 Dec 2026: "if we can add something else to show our novel
angle we do that"). Post hoc and exploratory: added after the test split was scored, outside the frozen analysis
plan (Section 8 lists it).

## Why

On test, PageRank from region and period seeds ranks below BM25 (H1), and the error analysis
(`results/benchmark/error_analysis_test_v1.md`) found the graph ahead only where a relevant document sits close to
the seeds among few other documents. That finding used the relevance labels, so it cannot be used to choose a system
for a new query. The question here is whether a measure known before retrieval, with no labels, tells the same
story, and whether choosing per query between the graph and BM25 on that measure beats either alone.

Prior work: query performance prediction estimates difficulty from the query and the collection before or after
retrieval (Cronen-Townsend, Zhou and Croft, SIGIR 2002; Carmel and Yom-Tov 2010), for text retrieval. Hub bias in
PageRank-based retrieval, where the walk drains into high-degree nodes, is described for graph RAG by CatRAG
(arXiv 2602.01965), and HippoRAG's PageRank
(Gutiérrez et al., NeurIPS 2024) is found to favour passages where frequent entities appear (arXiv 2503.04338). Adaptive-RAG (Jeong et al., NAACL 2024) routes
queries between retrieval strategies with a trained classifier. None of these uses the size of the seeds'
neighbourhood as a label-free predictor of graph versus text retrieval.

## Options

| Option | For | Against |
| --- | --- | --- |
| A. Neighbourhood size (documents within one / two steps of the seeds), rule fitted on dev, applied to test once | No labels, no training, one number per query; the graph and seeds are those of the H1 run | Dev is small (34 queries with seeds), so the threshold is coarse |
| B. Seed count or seed degree | Simpler | Seed count ignores how broad each seed is; degree ignores overlap between seeds |
| C. A trained classifier (Adaptive-RAG style) on dev | Can combine many signals | 37 scored dev queries are too few to train on without overfitting |
| D. Post-retrieval predictors (score spread of the PageRank ranking) | Standard in QPP | Needs the walk to run first; harder to explain |

## Decision

Option A. `src/benchmark/seed_specificity.py fit --split dev` picks the measure (N1 or N2) and threshold that give the
best routed mean NDCG@10 on dev and writes them to `results/benchmark/seed_specificity_rule_v1.json`; `apply --split
test` reads that file and reports the correlation and the routed system against BM25 and against the graph (two
paired randomization tests, Holm across them). The per-query best of the two is reported as a ceiling.

## Consequences

The result is reported as post hoc and exploratory, never as a test of the frozen plan. The rule file is committed
with the results so anyone can check that the threshold was not chosen on test.
