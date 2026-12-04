# Findings: test split

Generated 2026-12-04 at commit `f84d8c6` by `src/benchmark/findings.py` from the evaluation files in `results/benchmark/`; do not edit by hand. Confirmatory: H1-H6 only, with one Holm correction across the six (`docs/plan/analysis_plan.md`). Everything else is secondary; post hoc analyses are labelled as such where they appear.

## Headline

Test split: 158 queries scored (32 had no document judged relevant), 16,225 (query, document) pairs pooled from 31 runs and judged by google/gemma-4-31b-it for $3.59 in total. Built by `src/benchmark/findings.py` from the evaluation files; the full report is [`results/benchmark/findings_test_v1.md`](../../results/benchmark/findings_test_v1.md).

| | Hypothesis (frozen analysis plan) | Difference | p (Holm) | Verdict |
| --- | --- | --- | --- | --- |
| H1 | Graph retrieval alone ranks differently from BM25 (two-sided; dev suggests lower) | -0.094 (nDCG@10) | 0.002 | differs: graph lower |
| H2 | Adding graph retrieval to text fusion finds more relevant documents | +0.094 (R(rel=2)@100) | 0.001 | supported |
| H3 | The reach comes from the graph's structure, not only from knowing the entities | +0.056 (R(rel=2)@100) | 0.004 | supported |
| H4 | The best combination ranks better than the best single text system | +0.117 (nDCG@10) | 0.001 | supported |
| H5 | On Hindi and Kannada queries, a graph-including system beats translate-then-search | +0.083 (nDCG@10) | 0.021 | supported |
| H6 | Graph retrieval's gap to text depends on the kind of query: it is smaller on queries with a target entity than on queries without one | +0.188 (nDCG@10) | 0.004 | supported |

![Primary hypotheses with 95% intervals](../../docs/figures/primary_test_v1.svg)

Best ranking: **LambdaMART with graph features**, nDCG@10 0.667 [0.639, 0.695], against BM25's 0.446 and BGE-M3's 0.524. Graph retrieval alone ranks below BM25, but inside a fusion it reaches more relevant documents: Recall@100 0.816 with the graph against 0.723 without. (LambdaMART is trained by 5-fold cross-validation on the test labels, split by query, as the plan sets out.)

Two secondary results stand out. Across scripts: of the relevant documents written in another language than the query, the fusion's top 100 holds 0.266 without the graph and 0.454 with it (S2, p < 0.001). And the same Wikidata facts reach more as graph structure than written into the passages as text: Recall@100 +0.098 (S10, p Holm < 0.001).

![Every system's nDCG@10](../../docs/figures/systems_test_v1.svg)

![Recall@100: what each fusion reaches](../../docs/figures/reach_test_v1.svg)

Post hoc, exploratory (decision 0046): how many documents sit one step from a query's seeds, known before anything is retrieved, predicts when the graph beats BM25 (Spearman -0.28, p 0.001). A router fitted on the development queries sends 32 of 158 test queries to the graph and the rest to BM25, and ranks above BM25: nDCG@10 +0.032 [+0.009, +0.058], p Holm 0.008 ([report](../../results/benchmark/seed_specificity_test_v1.md)).

## Every system

| System | Run | Family | nDCG@10 [95% CI] | Recall@100 [95% CI] |
| --- | --- | --- | --- | --- |
| LambdaMART with graph features | `ltr_rp_ce_test_v1` | Reranking | 0.667 [0.639, 0.695] | 0.816 [0.777, 0.854] |
| Cross-encoder over graph fusion, entity context | `bge_reranker_rp_ctx_test_v1` | Reranking | 0.658 [0.627, 0.687] | 0.735 [0.691, 0.776] |
| LambdaMART without graph features | `ltr_rp_ce_nograph_test_v1` | Reranking | 0.647 [0.617, 0.676] | 0.816 [0.777, 0.854] |
| Cross-encoder over graph fusion | `bge_reranker_rp_test_v1` | Reranking | 0.642 [0.610, 0.672] | 0.735 [0.691, 0.776] |
| Cross-encoder over text fusion | `bge_reranker_text_test_v1` | Reranking | 0.622 [0.592, 0.653] | 0.663 [0.613, 0.709] |
| Fusion: BM25 + facet-text BGE-M3 + graph | `rrf_facets_rp_hub0_test_v1` | Fusion | 0.561 [0.526, 0.594] | 0.794 [0.752, 0.834] |
| BGE-M3 over facet text | `bge_m3_all_facets_test_v1` | Meaning (dense) | 0.556 [0.522, 0.589] | 0.643 [0.593, 0.693] |
| Fusion: BM25 + BGE-M3 + unrepaired graph | `rrf_rp_raw_hub0_test_v1` | Fusion | 0.554 [0.519, 0.588] | 0.816 [0.777, 0.854] |
| Fusion: BM25 + BGE-M3 + graph | `rrf_rp_hub0_test_v1` | Fusion | 0.554 [0.519, 0.588] | 0.816 [0.777, 0.854] |
| Fusion: BM25 + BGE-M3 + PageRank | `rrf_test_v1` | Fusion | 0.541 [0.505, 0.576] | 0.757 [0.712, 0.799] |
| Fusion: BM25 + facet-text BGE-M3 | `rrf_facets_test_v1` | Fusion | 0.536 [0.502, 0.569] | 0.719 [0.670, 0.763] |
| Fusion: BM25 + BGE-M3 | `rrf_text_test_v1` | Fusion | 0.531 [0.495, 0.566] | 0.723 [0.674, 0.767] |
| BGE-M3 | `bge_m3_all_test_v1` | Meaning (dense) | 0.524 [0.490, 0.558] | 0.664 [0.613, 0.714] |
| Fusion: BM25 + BGE-M3 + entity BM25 | `rrf_ent_test_v1` | Fusion | 0.518 [0.481, 0.552] | 0.760 [0.714, 0.803] |
| BM25 | `bm25_test_v1` | Words | 0.446 [0.409, 0.481] | 0.554 [0.498, 0.607] |
| BM25 + RM3 | `bm25_rm3_test_v1` | Words | 0.436 [0.396, 0.474] | 0.532 [0.476, 0.585] |
| BM25, entity-expanded | `bm25_ent_a050_test_v1` | Words | 0.408 [0.370, 0.448] | 0.530 [0.472, 0.588] |
| MiniLM-L12 (multilingual) | `minilm_l12_multi_test_v1` | Meaning (dense) | 0.354 [0.317, 0.390] | 0.380 [0.326, 0.435] |
| PageRank, region + period seeds | `ppr_rp_hub0_test_v1` | Graph | 0.352 [0.309, 0.395] | 0.287 [0.227, 0.347] |
| PageRank, region + period seeds, unrepaired graph | `ppr_rp_raw_hub0_test_v1` | Graph | 0.352 [0.309, 0.395] | 0.287 [0.227, 0.347] |
| multilingual-e5-large | `e5_large_test_v1` | Meaning (dense) | 0.339 [0.307, 0.371] | 0.499 [0.447, 0.552] |
| MiniLM-L6 | `minilm_l6_test_v1` | Meaning (dense) | 0.316 [0.283, 0.349] | 0.370 [0.318, 0.422] |
| PageRank, entity seeds, hubs down | `ppr_hub0_test_v1` | Graph | 0.233 [0.185, 0.281] | 0.207 [0.150, 0.265] |
| PageRank, entity seeds | `ppr_test_v1` | Graph | 0.223 [0.179, 0.268] | 0.203 [0.145, 0.261] |

## Secondary hypotheses

| | Statement (the plan) | Result | Source |
| --- | --- | --- | --- |
| S1 | Reach concentrates where coverage is thin: H2's per-query Recall@100 gain is larger for sparse-tier than rich-tier queries | sparse minus rich gain -0.037 (p 0.659); slope on coverage +0.033 (p 0.791) | `test_reach_v1` |
| S2 | Reach concentrates across scripts: among relevant documents in another language than the query, the share in the top 100 is higher with graph than without | share of other-script relevant documents in the top 100: 0.266 without graph, 0.454 with (+0.189, p < 0.001; 73 queries) | `reach_test_...json` |
| S3 | With correct links, graph retrieval alone beats text on entity queries | PageRank from the target entity (oracle, 42 queries) vs BM25 +0.120 (p Holm 0.061); vs BGE-M3 -0.024 (p Holm 0.574) | `test_oracle_v1` |
| S4 | Graph features add little inside LambdaMART | graph features in LambdaMART +0.020 nDCG@10, 95% interval [+0.008, +0.033] (p 0.003); the plan reads "adds little" only if the interval excludes gains above 0.03: it does not | `test_stack_v1` |
| S5 | Entity context helps the cross-encoder across scripts (decision 0040) | entity context +0.001 nDCG@10 (p 0.894; 73 queries with a relevant document in another script) | `test_ctx_v1` |
| S6 | Coverage tiers (decision 0031, unchanged from revision 1): RQ1 and RQ3 per tier; tier interaction; regression on coverage | H1's pair: sparse minus rich +0.134 (p 0.194); H5's pair: sparse minus rich -0.172 (p 0.095) | `test_v1`, `test_translate_v1` tier files |
| S7 | The judge agrees with people on test as on the dev pilot | computed when the two blind validation sheets are filled in | `validation_test_v1` |
| S8 | Corpus gaps, not systems, explain queries with no relevant document | 32 of 190 queries have no document judged relevant in the pooled top 10 (the deeper diagnostic pool was built on dev only) | `test_v1` |
| S9 | Repairing the knowledge graph by query-independent integrity constraints improves retrieval where the repairs apply (decision 0043) | the repairs change the seeds of 1 query, too few for the paired test; the repaired graph's dropped edges reorder the PageRank ranking of 10 queries (exploratory) | `data/queries/..._repair.tsv`, the two run files |
| S10 | Facts used as graph structure reach documents that the same facts written as text do not (decision 0044) | Recall@100: facts as graph minus facts as text +0.098 (p Holm < 0.001); both minus text +0.076 (p Holm 0.002); both minus graph -0.022 (p 0.088) | `test_facets_*` |
| S11 | The graph's reach survives reranking where coverage is thin | graph-including minus text-only candidates +0.020 nDCG@10 (p 0.002); sparse minus rich +0.031 (p 0.334) | `test_ce_reach_v1` |
| S12 | Region and period seeds help graph retrieval (revision 2's H6) | region and period seeds minus entity seeds +0.119 nDCG@10 (p < 0.001) | `test_seeding_v1` |
| S13 | Linking loss is small (decision 0041 addendum) | dev only, by design (linking-loss table, decision 0041 addendum) | `results/benchmark/` dev files |

![Graph minus text by coverage tier](../../docs/figures/tiers_test_v1.svg)

## Judging

16,225 judgements for 16,225 pooled pairs; model google/gemma-4-31b-it; total cost $3.59 (from each judgement's recorded cost). Labels are LLM-judged; the human validation (S7) is reported separately when the sheets are done.

## Further analyses (post hoc, exploratory)

- [H1-H6 with relevance from grade 1 and from grade 3](../../results/benchmark/sensitivity_test_v1.md)
- [where the graph lens wins and loses, with case studies](../../results/benchmark/error_analysis_test_v1.md)
- [seed specificity predicts when the graph beats BM25; a router fitted on dev (decision 0046)](../../results/benchmark/seed_specificity_test_v1.md)
- [graph repair as a quality result (S9)](../../results/graph/repair_quality_v1.md)
- [what the study cost, and query latency](../../results/benchmark/costs_v1.md)
