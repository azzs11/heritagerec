# Primary family (H1-H6), dev

Generated 2026-12-02 by `src/benchmark/primary.py` from `results/benchmark/dev_v1/per_query.tsv`, `results/benchmark/dev_translate_v1/per_query.tsv`; do not edit by hand. Holm across the six.

| # | System | Baseline | Measure | Queries | Difference | p | p (Holm) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | ppr_rp_hub0_dev_v1 | bm25_dev_v1 | nDCG@10 | 36 | -0.139 [-0.238, -0.037] | 0.0114 | 0.0570 |
| H2 | rrf_rp_hub0_dev_v1 | rrf_text_dev_v1 | R(rel=2)@100 | 36 | +0.102 [-0.009, +0.218] | 0.0768 | 0.1536 |
| H3 | rrf_rp_hub0_dev_v1 | rrf_ent_dev_v1 | R(rel=2)@100 | 36 | +0.093 [+0.027, +0.170] | 0.0122 | 0.0570 |
| H4 | bge_reranker_rp_dev_v1 | bge_m3_all_dev_v1 | nDCG@10 | 36 | +0.153 [+0.093, +0.227] | 0.0002 | 0.0012 |
| H5 | bge_reranker_rp_dev_v1 | bge_m3_all_translate_dev_v1 | nDCG@10 | 8 | +0.046 [-0.160, +0.293] | 0.7500 | 0.7500 |
| H6 | ppr_rp_hub0_dev_v1 | bm25_dev_v1 | nDCG@10 | 36 | +0.243 (groups 13 / 23) | 0.0232 | 0.0696 |
