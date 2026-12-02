#!/usr/bin/env bash
# The dev-split runs that run on the laptop: BM25, BM25+RM3 and Personalised PageRank (decisions 0023, 0026, 0027).
#
# Needs data/queries/dev_v1.tsv (written by `src.queries.curation finalize`) and the BM25 indexes
# (`src.retrieval.bm25 index`). The dense runs come from notebooks/dense_baselines.ipynb on Kaggle. PageRank runs at
# the three hub powers of decision 0027 (1 is the default; 0.5 and 0 are reported beside it, chosen on dev only).
# Never point this at test queries before docs/plan/analysis_plan.md is committed.
#
# Usage: bash scripts/run_dev_runs.sh
set -euo pipefail
cd "$(dirname "$0")/.."

QUERIES=data/queries/dev_v1.tsv
run() { echo "== $*"; uv run python -m "$@"; }

run src.retrieval.bm25 search --queries "$QUERIES"
run src.retrieval.bm25 search --queries "$QUERIES" --rm3
run src.graph_retrieval.query_seeds --queries "$QUERIES"
run src.graph_retrieval.ppr --queries data/queries/dev_v1_seeds.tsv --name ppr_dev_v1 --hub-power 1
run src.graph_retrieval.ppr --queries data/queries/dev_v1_seeds.tsv --name ppr_hub05_dev_v1 --hub-power 0.5
run src.graph_retrieval.ppr --queries data/queries/dev_v1_seeds.tsv --name ppr_hub0_dev_v1 --hub-power 0
# Region and period seeds, India never a seed (decision 0039): regions only, then regions and periods.
run src.graph_retrieval.query_seeds --queries "$QUERIES" --regions
run src.graph_retrieval.query_seeds --queries "$QUERIES" --regions --periods
for v in r rp; do
  run src.graph_retrieval.ppr --queries "data/queries/dev_v1_${v}_seeds.tsv" --name "ppr_${v}_dev_v1" --hub-power 1
  run src.graph_retrieval.ppr --queries "data/queries/dev_v1_${v}_seeds.tsv" --name "ppr_${v}_hub0_dev_v1" --hub-power 0
done
# Added layer and repairs (decisions 0042, 0043): type-layer seeds and walk; the unrepaired gazetteer for comparison.
if [ -f data/graph/type_v1/edges.tsv.gz ]; then
  run src.graph_retrieval.query_seeds --queries "$QUERIES" --regions --periods --types
  run src.graph_retrieval.ppr --queries data/queries/dev_v1_rpt_seeds.tsv --layers type --name ppr_rpt_dev_v1 --hub-power 1
  run src.graph_retrieval.ppr --queries data/queries/dev_v1_rpt_seeds.tsv --layers type --name ppr_rpt_hub0_dev_v1 --hub-power 0
  run src.graph_retrieval.ppr --queries data/queries/dev_v1_rp_seeds.tsv --layers type --name ppr_rp_tl_hub0_dev_v1 --hub-power 0
fi
run src.graph_retrieval.query_seeds --queries "$QUERIES" --regions --periods --raw-graph
run src.graph_retrieval.ppr --queries data/queries/dev_v1_rp_raw_seeds.tsv --name ppr_rp_raw_hub0_dev_v1 --hub-power 0 --raw-graph
# Oracle seeds, a diagnostic and never a system (decision 0041).
run src.graph_retrieval.oracle_seeds --split dev
run src.graph_retrieval.ppr --queries data/queries/dev_v1_oracle_seeds.tsv --name oracle_ppr_dev_v1 --hub-power 1
run src.graph_retrieval.ppr --queries data/queries/dev_v1_oracle_seeds.tsv --name oracle_ppr_hub0_dev_v1 --hub-power 0
# The author's facet marks (W4): all marks, entities only, region and period only.
if [ -f data/queries/dev_facets_v1.csv ]; then
  run src.graph_retrieval.oracle_seeds --split dev --source facets
  for v in facets facets_ent facets_rp; do
    run src.graph_retrieval.ppr --queries "data/queries/dev_v1_oracle_${v}_seeds.tsv" --name "oracle_${v}_ppr_hub0_dev_v1" --hub-power 0
  done
fi
# The entity-expanded BM25 control (decision 0033), at the three weights chosen among on dev.
for alpha in 0.25 0.5 1.0; do
  run src.retrieval.entity_bm25 --queries "$QUERIES" --alpha "$alpha"
done

# The translate-then-search control (decision 0019): once the Hindi and Kannada dev queries are translated
# (`src.queries.translate runs`), BM25 and BM25+RM3 search the English index with them.
TRANSLATED=data/queries/translate_dev_v1.tsv
if [ -f "$TRANSLATED" ]; then
  run src.retrieval.bm25 search --queries "$TRANSLATED"
  run src.retrieval.bm25 search --queries "$TRANSLATED" --rm3
fi

# Stage 2 and the inputs of stages 3 and 4, once the dense runs are back from Kaggle (notebooks/dense_baselines.ipynb):
# reciprocal rank fusion of the text, dense and graph lists (decision 0008), the graph features of the fused top 100
# (decision 0036), and the reranker's candidate list for notebooks/reranker.ipynb. LambdaMART (decision 0037) runs
# after judging: it needs the qrels.
RUNS=results/retrieval/runs
if [ -f "$RUNS/bge_m3_all_dev_v1.trec" ]; then
  run src.retrieval.fusion --name rrf_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" "$RUNS/ppr_dev_v1.trec"
  run src.retrieval.fusion --name rrf_rp_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" "$RUNS/ppr_rp_dev_v1.trec"
  run src.retrieval.fusion --name rrf_rp_hub0_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" \
    "$RUNS/ppr_rp_hub0_dev_v1.trec"
  # Reach controls (analysis plan H2, H3): text-only fusion, and fusion with entity-expanded BM25 in place of PageRank.
  if [ -f "$RUNS/bge_m3_all_facets_dev_v1.trec" ]; then  # decision 0044 (S10)
    run src.retrieval.fusion --name rrf_facets_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_facets_dev_v1.trec"
    run src.retrieval.fusion --name rrf_facets_rp_hub0_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" \
      "$RUNS/bge_m3_all_facets_dev_v1.trec" "$RUNS/ppr_rp_hub0_dev_v1.trec"
  fi
  run src.retrieval.fusion --name rrf_text_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec"
  run src.retrieval.fusion --name rrf_ent_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" \
    "$RUNS/bm25_ent_a050_dev_v1.trec"
  run src.retrieval.fusion --name rrf_rp_raw_hub0_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" \
    "$RUNS/ppr_rp_raw_hub0_dev_v1.trec"
  if [ -f "$RUNS/ppr_rpt_hub0_dev_v1.trec" ]; then
    run src.retrieval.fusion --name rrf_rpt_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" \
      "$RUNS/ppr_rpt_dev_v1.trec"
    run src.retrieval.fusion --name rrf_rpt_hub0_dev_v1 --runs "$RUNS/bm25_dev_v1.trec" "$RUNS/bge_m3_all_dev_v1.trec" \
      "$RUNS/ppr_rpt_hub0_dev_v1.trec"
  fi
  run src.graph_retrieval.features --seeds data/queries/dev_v1_seeds.tsv --candidates "$RUNS/rrf_dev_v1.trec" --name dev
  run src.graph_retrieval.features --seeds data/queries/dev_v1_rp_seeds.tsv --candidates "$RUNS/rrf_rp_hub0_dev_v1.trec" \
    --name dev_rp
  # The cross-encoder's candidate lists (decisions 0008, 0040): original, region and period, and text-only fusion.
  run src.retrieval.rerank prepare --candidates "$RUNS/rrf_dev_v1.trec" --split dev
  run src.retrieval.rerank prepare --candidates "$RUNS/rrf_rp_hub0_dev_v1.trec" --split dev --tag _rp
  run src.retrieval.rerank prepare --candidates "$RUNS/rrf_text_dev_v1.trec" --split dev --tag _text
else
  echo "== dense runs not back yet: fusion, graph features and the reranker's candidates wait for them"
fi
