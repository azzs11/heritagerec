# Linking loss: dev_linking_v1

Generated 2026-12-02T09:25:07Z by `src/benchmark/linking_loss.py` from `results/benchmark/dev_linking_v1/per_query.tsv` and `data/queries/dev_facets_v1.csv`; do not edit by hand. Diagnostic: the oracle runs read the author's facet marks.

## entity (17 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.555 [0.436, 0.669] | 0.765 [0.570, 0.928] |
| bm25_dev_v1 | 0.527 [0.396, 0.647] | 0.497 [0.314, 0.679] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.567 [0.450, 0.671] | 0.753 [0.561, 0.924] |
| oracle_facets_ppr_hub0_dev_v1 | 0.498 [0.382, 0.608] | 0.807 [0.655, 0.937] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.028 [0.006, 0.057] | 0.121 [0.012, 0.264] |
| oracle_ppr_hub0_dev_v1 | 0.462 [0.329, 0.587] | 0.658 [0.479, 0.829] |
| ppr_hub0_dev_v1 | 0.504 [0.360, 0.632] | 0.690 [0.477, 0.880] |
| ppr_rp_hub0_dev_v1 | 0.477 [0.339, 0.604] | 0.707 [0.506, 0.884] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | +0.021 [-0.074, +0.134], p 0.742 | +0.100 [-0.006, +0.259], p 0.496 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | +0.063 [-0.017, +0.166], p 0.308 | +0.064 [-0.078, +0.235], p 0.496 |

## facets only (19 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.484 [0.379, 0.577] | 0.510 [0.382, 0.642] |
| bm25_dev_v1 | 0.489 [0.396, 0.576] | 0.546 [0.396, 0.688] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| oracle_facets_ppr_hub0_dev_v1 | 0.226 [0.121, 0.343] | 0.142 [0.057, 0.239] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.226 [0.121, 0.343] | 0.142 [0.057, 0.239] |
| oracle_ppr_hub0_dev_v1 | 0.232 [0.128, 0.346] | 0.142 [0.057, 0.239] |
| ppr_hub0_dev_v1 | 0.128 [0.041, 0.230] | 0.018 [0.000, 0.053] |
| ppr_rp_hub0_dev_v1 | 0.272 [0.161, 0.391] | 0.159 [0.072, 0.256] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | -0.046 [-0.125, +0.000], p 0.510 | -0.018 [-0.053, +0.000], p 0.995 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | -0.128 [-0.230, -0.041], p 0.034 | -0.018 [-0.053, +0.000], p 0.995 |

## all (36 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.517 [0.438, 0.592] | 0.631 [0.511, 0.743] |
| bm25_dev_v1 | 0.507 [0.429, 0.580] | 0.523 [0.407, 0.635] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.268 [0.162, 0.376] | 0.356 [0.208, 0.509] |
| oracle_facets_ppr_hub0_dev_v1 | 0.354 [0.266, 0.445] | 0.456 [0.319, 0.591] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.133 [0.071, 0.205] | 0.132 [0.062, 0.217] |
| oracle_ppr_hub0_dev_v1 | 0.341 [0.249, 0.432] | 0.385 [0.261, 0.515] |
| ppr_hub0_dev_v1 | 0.305 [0.203, 0.407] | 0.335 [0.194, 0.481] |
| ppr_rp_hub0_dev_v1 | 0.368 [0.275, 0.460] | 0.418 [0.283, 0.554] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | -0.014 [-0.076, +0.049], p 0.648 | +0.038 [-0.020, +0.116], p 0.500 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | -0.038 [-0.111, +0.035], p 0.330 | +0.021 [-0.056, +0.104], p 0.756 |
