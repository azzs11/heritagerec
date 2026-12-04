# Cost and speed

Generated 2026-12-04 by `src/benchmark/costs.py`; do not edit by hand. Recorded figures are read from the files each step wrote; latency is measured on the hardware named below.

## Relevance judging (OpenRouter)

| File | Pairs | US$ | US$ per 1,000 pairs | Input tokens | Output tokens | Model |
| --- | --- | --- | --- | --- | --- | --- |
| `results/judging/dev_deep_judgements_v1.jsonl` | 1,201 | 0.26 | 0.213 | 1,216,940 | 219,005 | google/gemma-4-31b-it |
| `results/judging/dev_judgements_v1.jsonl` | 5,750 | 1.17 | 0.203 | 5,410,903 | 1,056,658 | google/gemma-4-31b-it |
| `results/judging/discarded/dev_pilot_max160_v1.jsonl` | 100 | 0.02 | 0.241 | 134,319 | 14,272 | google/gemma-4-31b-it |
| `results/judging/test_judgements_v1.jsonl` | 16,225 | 3.59 | 0.221 | 17,201,670 | 3,001,022 | google/gemma-4-31b-it |
| **All** | **23,276** | **5.04** | | | | |

## Dense encoding of the corpus passages

| Report | Model | Passages | Hours | Device | Precision |
| --- | --- | --- | --- | --- | --- |
| dense_bge_m3_facets_v1 | BAAI/bge-m3 | 282,274 | 2.13 | Apple M5 GPU (MPS) | float16 |
| dense_bge_m3_v1 | BAAI/bge-m3 | 282,274 | 2.31 | Apple M5 GPU (MPS) | float16 |
| dense_e5_large_v1 | intfloat/multilingual-e5-large | 282,274 | 2.54 | Apple M5 GPU (MPS) | float16 |
| dense_minilm_l12_multi_v1 | sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 282,274 | 0.09 | Apple M5 GPU (MPS) | float16 |
| dense_minilm_l6_v1 | sentence-transformers/all-MiniLM-L6-v2 | 282,274 | 0.04 | Apple M5 GPU (MPS) | float16 |

## Cross-encoder reranking

| Run | Queries | Pairs scored | Hours | Seconds per query |
| --- | --- | --- | --- | --- |
| bge_reranker_rp_ctx_dev_v1 | 48 | 20,882 | 0.74 | 55.3 |
| bge_reranker_rp_ctx_test_v1 | 190 | 87,524 | 2.95 | 55.9 |
| bge_reranker_rp_dev_v1 | 48 | 20,882 | 0.72 | 54.1 |
| bge_reranker_rp_test_v1 | 190 | 87,524 | 2.66 | 50.5 |
| bge_reranker_text_dev_v1 | 48 | 24,529 | 0.84 | 62.7 |
| bge_reranker_text_test_v1 | 190 | 101,964 | 3.01 | 57.0 |

## Query latency of the served systems (test queries)

Apple M5, 16 GB, macOS-27.0-arm64-arm-64bit, Python 3.12.16. Through the FastAPI app in-process (no network); graph ranking uses the first ten seeds. Server start-up (corpus, graph, indexes): 6.4 s.

| System | Queries | Median ms | 95th percentile ms | Max ms |
| --- | --- | --- | --- | --- |
| bm25 | 190 | 360.9 | 466.1 | 519.8 |
| bm25_rm3 | 190 | 352.1 | 446.4 | 471.1 |
| graph_ppr | 175 | 431.0 | 1190.6 | 1312.6 |
