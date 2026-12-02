# Linking loss: dev_linking_v1

Generated 2026-12-02T10:06:06Z by `src/benchmark/linking_loss.py` from `results/benchmark/dev_linking_v1/per_query.tsv` and `data/queries/dev_facets_v1.csv`; do not edit by hand. Diagnostic: the oracle runs read the author's facet marks.

## entity (17 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.549 [0.428, 0.662] | 0.765 [0.570, 0.928] |
| bm25_dev_v1 | 0.522 [0.391, 0.642] | 0.495 [0.312, 0.679] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.557 [0.443, 0.658] | 0.744 [0.549, 0.913] |
| oracle_facets_ppr_hub0_dev_v1 | 0.494 [0.378, 0.604] | 0.797 [0.643, 0.931] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.027 [0.006, 0.052] | 0.114 [0.012, 0.244] |
| oracle_ppr_hub0_dev_v1 | 0.458 [0.325, 0.583] | 0.646 [0.467, 0.818] |
| ppr_hub0_dev_v1 | 0.495 [0.354, 0.620] | 0.680 [0.467, 0.869] |
| ppr_rp_hub0_dev_v1 | 0.472 [0.335, 0.599] | 0.698 [0.493, 0.879] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | +0.021 [-0.074, +0.134], p 0.742 | +0.100 [-0.006, +0.259], p 0.496 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | +0.062 [-0.017, +0.166], p 0.308 | +0.064 [-0.078, +0.235], p 0.496 |

## facets only (20 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.479 [0.385, 0.569] | 0.492 [0.362, 0.622] |
| bm25_dev_v1 | 0.472 [0.384, 0.555] | 0.568 [0.421, 0.709] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] |
| oracle_facets_ppr_hub0_dev_v1 | 0.206 [0.112, 0.306] | 0.125 [0.052, 0.207] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.206 [0.112, 0.306] | 0.125 [0.052, 0.207] |
| oracle_ppr_hub0_dev_v1 | 0.212 [0.119, 0.311] | 0.125 [0.052, 0.207] |
| ppr_hub0_dev_v1 | 0.120 [0.039, 0.216] | 0.017 [0.000, 0.050] |
| ppr_rp_hub0_dev_v1 | 0.249 [0.149, 0.352] | 0.142 [0.067, 0.224] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | -0.044 [-0.118, +0.000], p 0.487 | -0.017 [-0.050, +0.000], p 1.000 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | -0.120 [-0.216, -0.039], p 0.029 | -0.017 [-0.050, +0.000], p 1.000 |

## all (37 scored queries)

| System | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| bge_m3_all_dev_v1 | 0.511 [0.435, 0.585] | 0.618 [0.495, 0.730] |
| bm25_dev_v1 | 0.495 [0.420, 0.569] | 0.535 [0.421, 0.646] |
| oracle_facets_ent_ppr_hub0_dev_v1 | 0.256 [0.158, 0.361] | 0.342 [0.199, 0.490] |
| oracle_facets_ppr_hub0_dev_v1 | 0.338 [0.250, 0.427] | 0.434 [0.301, 0.570] |
| oracle_facets_rp_ppr_hub0_dev_v1 | 0.123 [0.066, 0.188] | 0.120 [0.057, 0.194] |
| oracle_ppr_hub0_dev_v1 | 0.325 [0.236, 0.414] | 0.364 [0.244, 0.491] |
| ppr_hub0_dev_v1 | 0.292 [0.197, 0.389] | 0.322 [0.186, 0.465] |
| ppr_rp_hub0_dev_v1 | 0.352 [0.262, 0.439] | 0.397 [0.270, 0.531] |

| Oracle minus linker | nDCG@10 | R(rel=2)@100 |
| --- | --- | --- |
| oracle_facets_ppr_hub0_dev_v1 - ppr_rp_hub0_dev_v1 | -0.014 [-0.072, +0.047], p 0.643 | +0.037 [-0.019, +0.115], p 0.517 |
| oracle_facets_ent_ppr_hub0_dev_v1 - ppr_hub0_dev_v1 | -0.036 [-0.107, +0.034], p 0.319 | +0.020 [-0.054, +0.104], p 0.769 |
