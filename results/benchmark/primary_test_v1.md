# Primary family (H1-H6), test

Generated 2026-12-04 by `src/benchmark/primary.py` from `results/benchmark/test_v1/per_query.tsv`, `results/benchmark/test_translate_v1/per_query.tsv`; do not edit by hand. Holm across the six.

| # | System | Baseline | Measure | Queries | Difference | p | p (Holm) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | ppr_rp_hub0_test_v1 | bm25_test_v1 | nDCG@10 | 158 | -0.094 [-0.146, -0.043] | 0.0006 | 0.0024 |
| H2 | rrf_rp_hub0_test_v1 | rrf_text_test_v1 | R(rel=2)@100 | 158 | +0.094 [+0.057, +0.133] | 0.0002 | 0.0012 |
| H3 | rrf_rp_hub0_test_v1 | rrf_ent_test_v1 | R(rel=2)@100 | 158 | +0.056 [+0.022, +0.092] | 0.0020 | 0.0040 |
| H4 | bge_reranker_rp_test_v1 | bge_m3_all_test_v1 | nDCG@10 | 158 | +0.117 [+0.088, +0.148] | 0.0002 | 0.0012 |
| H5 | bge_reranker_rp_test_v1 | bge_m3_all_translate_test_v1 | nDCG@10 | 34 | +0.083 [+0.016, +0.148] | 0.0214 | 0.0214 |
| H6 | ppr_rp_hub0_test_v1 | bm25_test_v1 | nDCG@10 | 158 | +0.188 (groups 47 / 111) | 0.0012 | 0.0036 |
