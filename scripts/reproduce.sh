#!/usr/bin/env bash
# One command that rebuilds every result from the saved raw responses and the committed author inputs
# (specification Section 10: "one command reproduces every number").
#
# Order: the corpus, graph and interface data (scripts/build_corpus.sh, replaying saved responses, so no requests);
# the coverage audit from the author's matches; the dev runs on the laptop; then, when the inputs exist, judging,
# evaluation and the reports. A step whose input is not there yet is skipped with the reason, never faked. Runs that
# need a GPU (query generation, dense encoding, translation, reranking, judging) come from the notebooks; their
# outputs are inputs here.
#
# Usage: bash scripts/reproduce.sh          everything, from the saved raw responses (hours; see REPRODUCE.md)
#        bash scripts/reproduce.sh --fast   the test evaluation, the six primary tests, the findings and the README's
#                                           results block, from the committed runs and qrels (minutes, no network);
#                                           fails if any number differs from the committed one
set -euo pipefail
cd "$(dirname "$0")/.."

run() { echo "== $*"; uv run python -m "$@"; }
skip() { echo "-- skipped: $*"; }

if [ "${1:-}" = --fast ]; then
  PY=${PYTHON:-uv run python}  # the Docker image sets PYTHON=python
  fast() { echo "== $*"; $PY -m "$@"; }
  fast src.benchmark.reproduce_check snapshot
  # shellcheck disable=SC2046
  fast src.benchmark.evaluate --name test_v1 --split test --qrels data/qrels/test_v1.qrels \
    --queries data/queries/test_v1.tsv --runs $($PY -m src.benchmark.reproduce_check runs test_v1) \
    --baseline bm25_test_v1 --groups data/queries/test_v1_groups.tsv
  # shellcheck disable=SC2046
  fast src.benchmark.evaluate --name test_translate_v1 --split test --qrels data/qrels/test_v1.qrels \
    --queries data/queries/translate_test_v1.tsv --runs $($PY -m src.benchmark.reproduce_check runs test_translate_v1) \
    --baseline bm25_test_v1
  fast src.benchmark.primary --split test --evals test_v1 test_translate_v1 --queries data/queries/test_v1.jsonl
  fast src.benchmark.findings --split test --readme
  fast src.benchmark.reproduce_check compare
  exit 0
fi

bash scripts/build_corpus.sh
run src.graph.proximity_layer

# Coverage audit (decisions 0031, 0032): lists, then the rates from the author's matches.
run src.coverage_audit.sources
run src.coverage_audit.lists
if [ -f results/coverage_audit/match_sheet_v1.csv ]; then run src.coverage_audit.fill; else skip "coverage rates: no match sheet"; fi
filled() {  # true when the CSV's `match` column has any answer
  [ -f "$1" ] && uv run python -c "import csv,sys; sys.exit(0 if any(r['match'].strip() for r in csv.DictReader(open('$1', encoding='utf-8-sig'))) else 1)"
}
if filled results/coverage_audit/recheck_sheet_v1.csv; then
  run src.coverage_audit.recheck agreement
else
  skip "second-pass agreement: the second pass is not done"
fi
run src.corpus.link_check
run src.corpus.data_card

# Queries and the dev runs (decisions 0021, 0023, 0026, 0027, 0033).
if [ -f data/queries/curation_v1.csv ]; then run src.queries.curation finalize; else skip "query split: not curated yet"; fi
if [ -f data/queries/dev_v1.tsv ]; then bash scripts/run_dev_runs.sh; else skip "dev runs: no dev queries"; fi

# Judging, evaluation, the tier analysis and the interim report (decisions 0022, 0031, 0037).
if [ -f results/judging/dev_judgements_v1.jsonl ]; then
  run src.benchmark.judging qrels --split dev
  labelled() { [ -f "$1" ] && uv run python -c "import csv,sys; sys.exit(0 if all(r['label'].strip() for r in csv.DictReader(open('$1', encoding='utf-8-sig'))) else 1)"; }
  if labelled data/judging/dev_pilot_sheet_v1.csv; then run src.benchmark.judging agreement --split dev; else skip "pilot agreement: the pilot sheet is not fully labelled"; fi
  if labelled data/judging/dev_pilot_sheet_v2.csv; then run src.benchmark.judging agreement --split dev --sheet v2; else skip "pilot agreement: the second pass is not fully labelled"; fi
  # Translated runs cover only the Hindi and Kannada dev queries, so they are scored on those queries alone,
  # beside the same systems on the original queries; every other run is scored on all dev queries.
  runs=$(ls results/retrieval/runs/*_dev_v1.trec | grep -v _translate_)
  # shellcheck disable=SC2086
  run src.benchmark.evaluate --name dev_v1 --split dev --qrels data/qrels/dev_v1.qrels --queries data/queries/dev_v1.tsv \
    --runs $runs --baseline bm25_dev_v1 --groups data/queries/dev_v1_groups.tsv
  # Query kind (analysis plan H6): the graph's gap to BM25 on queries with and without a target entity.
  run src.benchmark.tier_analysis --name dev_v1 --queries data/queries/dev_v1.jsonl \
    --graph ppr_rp_hub0_dev_v1 --text bm25_dev_v1
  translated=$(ls results/retrieval/runs/*_translate_dev_v1.trec 2>/dev/null || true)
  if [ -n "$translated" ]; then
    originals=$(for f in $translated; do echo "${f/_translate_dev_v1/_dev_v1}"; done)
    # shellcheck disable=SC2086
    run src.benchmark.evaluate --name dev_translate_v1 --split dev --qrels data/qrels/dev_v1.qrels \
      --queries data/queries/translate_dev_v1.tsv --runs $translated $originals --baseline bm25_dev_v1
  fi
  # The primary family H1-H6 with one Holm correction (analysis plan Section 1.1).
  if [ -f results/benchmark/dev_translate_v1/per_query.tsv ]; then
    run src.benchmark.primary --split dev --evals dev_v1 dev_translate_v1 --queries data/queries/dev_v1.jsonl
  fi
  # Reach (analysis plan H2, H3, S1, S2, S11) and the power figures (Section 5).
  R=results/retrieval/runs
  if [ -f "$R/rrf_text_dev_v1.trec" ] && [ -f "$R/rrf_ent_dev_v1.trec" ]; then
    run src.benchmark.evaluate --name dev_reach_v1 --split dev --qrels data/qrels/dev_v1.qrels \
      --queries data/queries/dev_v1.tsv --runs "$R/rrf_text_dev_v1.trec" "$R/rrf_ent_dev_v1.trec" \
      "$R/rrf_rp_hub0_dev_v1.trec" --baseline rrf_text_dev_v1 --test-measure "R(rel=2)@100"
    run src.benchmark.tier_analysis --name dev_reach_v1 --queries data/queries/dev_v1.jsonl \
      --graph rrf_rp_hub0_dev_v1 --text rrf_text_dev_v1 --measure "R(rel=2)@100"
    run src.benchmark.reach --split dev --qrels data/qrels/dev_v1.qrels \
      --runs "$R/rrf_text_dev_v1.trec" "$R/rrf_rp_hub0_dev_v1.trec"
    run src.benchmark.power --name dev_v1 --pairs ppr_rp_hub0_dev_v1:bm25_dev_v1 \
      bge_reranker_rp_dev_v1:bge_m3_all_dev_v1 ppr_rp_hub0_dev_v1:ppr_dev_v1
    run src.benchmark.power --name dev_reach_v1 --pairs rrf_rp_hub0_dev_v1:rrf_text_dev_v1 \
      rrf_rp_hub0_dev_v1:rrf_ent_dev_v1 --measure "R(rel=2)@100"
  fi
  # Metadata as text or as graph (analysis plan S10, decision 0044): the same facts as a facet-prefixed dense run
  # against PageRank, inside the same fusion, and both together.
  if [ -f "$R/rrf_facets_dev_v1.trec" ] && [ -f "$R/rrf_facets_rp_hub0_dev_v1.trec" ]; then
    for m in "nDCG@10" "R(rel=2)@100"; do
      [ "$m" = "nDCG@10" ] && name=dev_facets_v1 || name=dev_facets_recall_v1
      run src.benchmark.evaluate --name "$name" --split dev --qrels data/qrels/dev_v1.qrels \
        --queries data/queries/dev_v1.tsv --runs "$R/bge_m3_all_dev_v1.trec" "$R/bge_m3_all_facets_dev_v1.trec" \
        "$R/rrf_text_dev_v1.trec" "$R/rrf_facets_dev_v1.trec" "$R/rrf_rp_hub0_dev_v1.trec" \
        "$R/rrf_facets_rp_hub0_dev_v1.trec" --baseline rrf_facets_dev_v1 --test-measure "$m"
    done
    # S10's "both together vs each": the same runs against the graph fusion.
    run src.benchmark.evaluate --name dev_facets_vs_graph_v1 --split dev --qrels data/qrels/dev_v1.qrels \
      --queries data/queries/dev_v1.tsv --runs "$R/rrf_rp_hub0_dev_v1.trec" "$R/rrf_facets_rp_hub0_dev_v1.trec" \
      --baseline rrf_rp_hub0_dev_v1 --test-measure "R(rel=2)@100"
  fi
  # Linking loss (W4): the linker's PageRank runs against seeds from the author's facet marks.
  if [ -f "$R/oracle_facets_ppr_hub0_dev_v1.trec" ]; then
    run src.benchmark.evaluate --name dev_linking_v1 --split dev --qrels data/qrels/dev_v1.qrels \
      --queries data/queries/dev_v1.tsv --runs "$R/ppr_hub0_dev_v1.trec" "$R/ppr_rp_hub0_dev_v1.trec" \
      "$R/oracle_ppr_hub0_dev_v1.trec" "$R/oracle_facets_ent_ppr_hub0_dev_v1.trec" \
      "$R/oracle_facets_rp_ppr_hub0_dev_v1.trec" "$R/oracle_facets_ppr_hub0_dev_v1.trec" "$R/bm25_dev_v1.trec" \
      "$R/bge_m3_all_dev_v1.trec" --baseline ppr_rp_hub0_dev_v1
    run src.benchmark.linking_loss --name dev_linking_v1 --pairs oracle_facets_ppr_hub0_dev_v1:ppr_rp_hub0_dev_v1 \
      oracle_facets_ent_ppr_hub0_dev_v1:ppr_hub0_dev_v1
  fi
  if [ -f "$R/bge_reranker_text_dev_v1.trec" ] && [ -f "$R/bge_reranker_rp_dev_v1.trec" ]; then
    run src.benchmark.evaluate --name dev_ce_reach_v1 --split dev --qrels data/qrels/dev_v1.qrels \
      --queries data/queries/dev_v1.tsv --runs "$R/bge_reranker_text_dev_v1.trec" "$R/bge_reranker_rp_dev_v1.trec" \
      --baseline bge_reranker_text_dev_v1
    run src.benchmark.tier_analysis --name dev_ce_reach_v1 --queries data/queries/dev_v1.jsonl \
      --graph bge_reranker_rp_dev_v1 --text bge_reranker_text_dev_v1
  fi
  # shellcheck disable=SC2086
  run src.benchmark.type_coverage --runs $runs
else
  skip "evaluation: the dev pool is not judged yet"
fi
run src.benchmark.interim
