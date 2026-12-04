# Sensitivity of H1-H6 to the relevance level (test, exploratory)

Generated 2026-12-04 by `src/benchmark/sensitivity.py` from `data/qrels/test_v1.qrels` and the committed runs; do not edit by hand. Post hoc: not part of the frozen analysis plan. Each level is its own Holm family of six; the frozen level reproduces `results/benchmark/primary_test_v1` exactly.

| Level | Relevant from | Scorable queries | # | Measure | Queries | Difference [95% CI] | p (Holm) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| frozen | 2 | 158 | H1 | nDCG@10 | 158 | -0.094 [-0.146, -0.043] | 0.0024 |
| frozen | 2 | 158 | H2 | R(rel=2)@100 | 158 | +0.094 [+0.057, +0.133] | 0.0012 |
| frozen | 2 | 158 | H3 | R(rel=2)@100 | 158 | +0.056 [+0.022, +0.092] | 0.0040 |
| frozen | 2 | 158 | H4 | nDCG@10 | 158 | +0.117 [+0.088, +0.148] | 0.0012 |
| frozen | 2 | 158 | H5 | nDCG@10 | 34 | +0.083 [+0.016, +0.148] | 0.0214 |
| frozen | 2 | 158 | H6 | nDCG@10 | 158 | +0.188 (groups 47 / 111) | 0.0036 |
| looser | 1 | 190 | H1 | nDCG@10 | 190 | -0.085 [-0.134, -0.035] | 0.0012 |
| looser | 1 | 190 | H2 | R(rel=1)@100 | 190 | +0.115 [+0.094, +0.136] | 0.0012 |
| looser | 1 | 190 | H3 | R(rel=1)@100 | 190 | +0.099 [+0.077, +0.122] | 0.0012 |
| looser | 1 | 190 | H4 | nDCG@10 | 190 | +0.107 [+0.080, +0.134] | 0.0012 |
| looser | 1 | 190 | H5 | nDCG@10 | 38 | +0.080 [+0.020, +0.139] | 0.0300 |
| looser | 1 | 190 | H6 | nDCG@10 | 190 | +0.133 (groups 56 / 134) | 0.0300 |
| stricter | 3 | 62 | H1 | nDCG@10 | 62 | +0.047 [-0.050, +0.145] | 0.6947 |
| stricter | 3 | 62 | H2 | R(rel=3)@100 | 62 | +0.082 [+0.004, +0.164] | 0.1904 |
| stricter | 3 | 62 | H3 | R(rel=3)@100 | 62 | +0.055 [-0.011, +0.126] | 0.3954 |
| stricter | 3 | 62 | H4 | nDCG@10 | 62 | +0.076 [+0.010, +0.148] | 0.1660 |
| stricter | 3 | 62 | H5 | nDCG@10 | 16 | +0.059 [-0.120, +0.249] | 0.6947 |
| stricter | 3 | 62 | H6 | nDCG@10 | 62 | +0.349 (groups 24 / 38) | 0.0048 |

Direction and significance at 0.05 (Holm), by level:

| # | frozen | looser | stricter |
| --- | --- | --- | --- |
| H1 | -, significant | -, significant | +, not significant |
| H2 | +, significant | +, significant | +, not significant |
| H3 | +, significant | +, significant | +, not significant |
| H4 | +, significant | +, significant | +, not significant |
| H5 | +, significant | +, significant | +, not significant |
| H6 | +, significant | +, significant | +, significant |
