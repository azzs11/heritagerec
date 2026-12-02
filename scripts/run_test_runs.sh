#!/usr/bin/env bash
# The test-split runs named in the frozen analysis plan (docs/plan/analysis_plan.md, Sections 1 and 3), on the laptop.
#
# Only the plan's systems run here, with the settings chosen on dev (nothing is tuned on test): BM25 and BM25+RM3; the
# four dense models (and BGE-M3 over the facet-prefixed passages, S10); PageRank from the linker's entity seeds (hub
# power 1 and 0) and from region and period seeds (hub power 0; raw graph too, S9); entity-expanded BM25 at the dev
# pick (H3); translate-then-search for the Hindi and Kannada queries (H5); the fusions of H2, H3, S9 and S10; and the
# cross-encoder over the region-and-period and the text-only fusions, with and without entity context (H4, S5, S11).
# LambdaMART (S4) needs the test qrels and runs after judging (scripts/judge_test.sh).
#
# Needs: the committed analysis plan, data/queries/test_v1.tsv (`src.queries.curation test-tsv`),
# data/queries/translate_test_v1.tsv (`src.queries.translate runs --split test`), the BM25 indexes, and the dense
# vectors (EMB, EMB_FACETS: folders written by `src.retrieval.dense encode`).
#
# Usage: EMB=~/heritagerec_embeddings EMB_FACETS=~/heritagerec_embeddings_facets bash scripts/run_test_runs.sh [cpu|gpu|all]
set -euo pipefail
cd "$(dirname "$0")/.."

PART=${1:-all}
Q=data/queries/test_v1.tsv
T=data/queries/translate_test_v1.tsv
R=results/retrieval/runs
EMB=${EMB:-$HOME/heritagerec_embeddings}
EMB_FACETS=${EMB_FACETS:-$HOME/heritagerec_embeddings_facets}
run() { echo "== $(date +%H:%M) $*"; uv run python -u -m "$@"; }
# Apple GPU runs: pinned libraries (decision 0024 addendum) and single-threaded OpenMP, which avoids a hang on macOS.
gpu() {
  echo "== $(date +%H:%M) $*"
  OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTORCH_ENABLE_MPS_FALLBACK=1 \
    uv run --with FlagEmbedding==1.4.2 --with transformers==4.57.6 --with sentence-transformers==5.7.0 \
    --with faiss-cpu==1.15.1 --with torch==2.15.0 python -u -m "$@"
}

git log -1 --format=%H -- docs/plan/analysis_plan.md | grep -q . || { echo "the analysis plan is not committed"; exit 1; }

if [ "$PART" = cpu ] || [ "$PART" = all ]; then
  run src.retrieval.bm25 search --queries "$Q"
  run src.retrieval.bm25 search --queries "$Q" --rm3
  run src.graph_retrieval.query_seeds --queries "$Q"
  run src.graph_retrieval.query_seeds --queries "$Q" --regions --periods
  run src.graph_retrieval.query_seeds --queries "$Q" --regions --periods --raw-graph
  run src.graph_retrieval.ppr --queries data/queries/test_v1_seeds.tsv --name ppr_test_v1 --hub-power 1
  run src.graph_retrieval.ppr --queries data/queries/test_v1_seeds.tsv --name ppr_hub0_test_v1 --hub-power 0
  run src.graph_retrieval.ppr --queries data/queries/test_v1_rp_seeds.tsv --name ppr_rp_hub0_test_v1 --hub-power 0
  run src.graph_retrieval.ppr --queries data/queries/test_v1_rp_raw_seeds.tsv --name ppr_rp_raw_hub0_test_v1 \
    --hub-power 0 --raw-graph
  # S3, a diagnostic and never a system (decision 0041): PageRank from the curation target entity alone.
  run src.graph_retrieval.oracle_seeds --split test --source entity
  run src.graph_retrieval.ppr --queries data/queries/test_v1_oracle_entity_seeds.tsv --name oracle_entity_ppr_hub0_test_v1 \
    --hub-power 0
  run src.retrieval.entity_bm25 --queries "$Q" --alpha 0.5
  run src.retrieval.bm25 search --queries "$T"
  run src.retrieval.bm25 search --queries "$T" --rm3
fi

if [ "$PART" = gpu ] || [ "$PART" = all ]; then
  P=data/passages/passages_v1.jsonl.gz
  # BGE-M3 first: the fusions and the cross-encoder's candidates need it.
  [ -f "$R/bge_m3_all_test_v1.trec" ] || gpu src.retrieval.dense search --model bge_m3 --emb "$EMB" --queries "$Q" --device mps
  run src.retrieval.fusion --name rrf_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec" "$R/ppr_test_v1.trec"
  run src.retrieval.fusion --name rrf_text_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec"
  run src.retrieval.fusion --name rrf_rp_hub0_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec" \
    "$R/ppr_rp_hub0_test_v1.trec"
  run src.retrieval.fusion --name rrf_ent_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec" \
    "$R/bm25_ent_a050_test_v1.trec"
  run src.retrieval.fusion --name rrf_rp_raw_hub0_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec" \
    "$R/ppr_rp_raw_hub0_test_v1.trec"
  run src.graph_retrieval.features --seeds data/queries/test_v1_rp_seeds.tsv --candidates "$R/rrf_rp_hub0_test_v1.trec" \
    --name test_rp
  run src.retrieval.rerank prepare --candidates "$R/rrf_rp_hub0_test_v1.trec" --split test --tag _rp
  run src.retrieval.rerank prepare --candidates "$R/rrf_text_test_v1.trec" --split test --tag _text
  [ -f "$R/bge_reranker_rp_test_v1.trec" ] || gpu src.retrieval.rerank score --split test --queries "$Q" --passages "$P" \
    --device mps --tag _rp
  [ -f "$R/bge_reranker_text_test_v1.trec" ] || gpu src.retrieval.rerank score --split test --queries "$Q" \
    --passages "$P" --device mps --tag _text
  for m in e5_large minilm_l12_multi minilm_l6; do
    [ -f "$R/${m}_test_v1.trec" ] || gpu src.retrieval.dense search --model "$m" --emb "$EMB" --queries "$Q" --device mps
  done
  for m in bge_m3 e5_large minilm_l12_multi minilm_l6; do
    out="$R/${m}_translate_test_v1.trec"; [ "$m" = bge_m3 ] && out="$R/bge_m3_all_translate_test_v1.trec"
    [ -f "$out" ] || gpu src.retrieval.dense search --model "$m" --emb "$EMB" --queries "$T" --device mps
  done
  [ -f "$R/bge_reranker_rp_ctx_test_v1.trec" ] || gpu src.retrieval.rerank score --split test --queries "$Q" \
    --passages "$P" --device mps --tag _rp --entity-context data/queries/test_v1_rp_seeds.tsv --run-tag _rp_ctx
  # S10: the same facts as text (decision 0044).
  [ -f "$R/bge_m3_all_facets_test_v1.trec" ] || gpu src.retrieval.dense search --model bge_m3 --emb "$EMB_FACETS" \
    --passages data/passages/passages_facets_v1.jsonl.gz --manifest data/passages/manifest_facets_v1.json \
    --queries "$Q" --run-suffix _facets --device mps
  run src.retrieval.fusion --name rrf_facets_test_v1 --runs "$R/bm25_test_v1.trec" "$R/bge_m3_all_facets_test_v1.trec"
  run src.retrieval.fusion --name rrf_facets_rp_hub0_test_v1 --runs "$R/bm25_test_v1.trec" \
    "$R/bge_m3_all_facets_test_v1.trec" "$R/ppr_rp_hub0_test_v1.trec"
fi
echo "== $(date +%H:%M) test runs done ($PART)"
