# Primary family (H1-H6), dev

Generated 2026-12-02 by `src/benchmark/primary.py` from `results/benchmark/dev_v1/per_query.tsv`, `results/benchmark/dev_translate_v1/per_query.tsv`; do not edit by hand. Holm across the six.

| # | System | Baseline | Measure | Queries | Difference | p | p (Holm) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | ppr_rp_hub0_dev_v1 | bm25_dev_v1 | nDCG@10 | 37 | -0.143 [-0.237, -0.043] | 0.0100 | 0.0500 |
| H2 | rrf_rp_hub0_dev_v1 | rrf_text_dev_v1 | R(rel=2)@100 | 37 | +0.065 [-0.057, +0.184] | 0.3108 | 0.7025 |
| H3 | rrf_rp_hub0_dev_v1 | rrf_ent_dev_v1 | R(rel=2)@100 | 37 | +0.055 [-0.033, +0.137] | 0.2342 | 0.7025 |
| H4 | bge_reranker_rp_dev_v1 | bge_m3_all_dev_v1 | nDCG@10 | 37 | +0.148 [+0.089, +0.220] | 0.0002 | 0.0012 |
| H5 | bge_reranker_rp_dev_v1 | bge_m3_all_translate_dev_v1 | nDCG@10 | 9 | +0.031 [-0.152, +0.252] | 0.7734 | 0.7734 |
| H6 | ppr_rp_hub0_dev_v1 | bm25_dev_v1 | nDCG@10 | 37 | +0.246 (groups 13 / 24) | 0.0158 | 0.0632 |
