#!/usr/bin/env bash
# Judge and evaluate the test split as the frozen analysis plan states (docs/plan/analysis_plan.md).
#
# After scripts/run_test_runs.sh. Steps: pool every test run's top 10 and judge it (Gemma, prompt v1, as on dev);
# LambdaMART on the judged pool (S4, 5-fold cross-validation by query), re-pooled and judged; then the evaluations of
# H1-H6 (one Holm correction, src.benchmark.primary) and the secondary hypotheses; then the two blind validation
# sheets (S7). BUDGET caps the judge's spending in US dollars for each judging pass.
#
# Usage: BUDGET=3 bash scripts/evaluate_test.sh [judge|evaluate|all]
set -euo pipefail
cd "$(dirname "$0")/.."

PART=${1:-all}
BUDGET=${BUDGET:-3}
R=results/retrieval/runs
Q=data/queries/test_v1.tsv
QRELS=data/qrels/test_v1.qrels
run() { echo "== $(date +%H:%M) $*"; uv run python -u -m "$@"; }
judge() {
  run src.benchmark.judging pool --split test
  run src.benchmark.judge_api --split test --max-usd "$BUDGET"
  run src.benchmark.judging qrels --split test
}
ev() { run src.benchmark.evaluate --split test --qrels "$QRELS" "$@"; }

if [ "$PART" = judge ] || [ "$PART" = all ]; then
  judge
  # S4: LambdaMART over the region-and-period fusion with the cross-encoder's score among the features, with and
  # without the graph group (decision 0037; the feature runs are those used on dev).
  for d in "" graph; do
    run src.retrieval.ltr --split test --tag _rp_ce --candidates "$R/rrf_rp_hub0_test_v1.trec" \
      --runs "$R/bge_reranker_rp_test_v1.trec" "$R/bm25_test_v1.trec" "$R/bm25_rm3_test_v1.trec" \
      "$R/bge_m3_all_test_v1.trec" "$R/e5_large_test_v1.trec" "$R/minilm_l12_multi_test_v1.trec" \
      "$R/bm25_ent_a050_test_v1.trec" "$R/ppr_rp_hub0_test_v1.trec" "$R/ppr_test_v1.trec" \
      --qrels "$QRELS" --graph-features data/features/test_rp_graph_v1.tsv ${d:+--drop $d}
  done
  judge  # the LambdaMART top 10s (re-pooling, decision 0022)
fi

if [ "$PART" = evaluate ] || [ "$PART" = all ]; then
  systems=$(ls $R/*_test_v1.trec | grep -v -e _translate_ -e oracle_)
  # shellcheck disable=SC2086
  ev --name test_v1 --queries "$Q" --runs $systems --baseline bm25_test_v1 --groups data/queries/test_v1_groups.tsv
  translated=$(ls $R/*_translate_test_v1.trec)
  originals=$(for f in $translated; do echo "${f/_translate_test_v1/_test_v1}"; done; echo "$R/bge_reranker_rp_test_v1.trec")
  # shellcheck disable=SC2086
  ev --name test_translate_v1 --queries data/queries/translate_test_v1.tsv --runs $translated $originals \
    --baseline bm25_test_v1
  # Primary family H1-H6, one Holm correction.
  run src.benchmark.primary --split test --evals test_v1 test_translate_v1 --queries data/queries/test_v1.jsonl
  # S6 (tiers, RQ1 and RQ3 pairs) and H6's groups.
  run src.benchmark.tier_analysis --name test_v1 --queries data/queries/test_v1.jsonl --graph ppr_rp_hub0_test_v1 \
    --text bm25_test_v1
  run src.benchmark.tier_analysis --name test_translate_v1 --queries data/queries/test_v1.jsonl \
    --graph bge_reranker_rp_test_v1 --text bge_m3_all_translate_test_v1
  # S1 and S2: reach by tier and across scripts.
  ev --name test_reach_v1 --queries "$Q" --runs "$R/rrf_text_test_v1.trec" "$R/rrf_ent_test_v1.trec" \
    "$R/rrf_rp_hub0_test_v1.trec" --baseline rrf_text_test_v1 --test-measure "R(rel=2)@100"
  run src.benchmark.tier_analysis --name test_reach_v1 --queries data/queries/test_v1.jsonl \
    --graph rrf_rp_hub0_test_v1 --text rrf_text_test_v1 --measure "R(rel=2)@100"
  run src.benchmark.reach --split test --qrels "$QRELS" --runs "$R/rrf_text_test_v1.trec" "$R/rrf_rp_hub0_test_v1.trec"
  # S3: graph from the target entity (oracle diagnostic) on the queries that have one in the graph.
  run src.benchmark.subsets entity --split test
  ev --name test_oracle_v1 --queries data/queries/test_v1_entity.tsv --runs "$R/oracle_entity_ppr_hub0_test_v1.trec" \
    "$R/bm25_test_v1.trec" "$R/bge_m3_all_test_v1.trec" --baseline oracle_entity_ppr_hub0_test_v1
  # S4: LambdaMART with and without the graph features.
  ev --name test_stack_v1 --queries "$Q" --runs "$R/ltr_rp_ce_test_v1.trec" "$R/ltr_rp_ce_nograph_test_v1.trec" \
    "$R/bge_reranker_rp_test_v1.trec" --baseline ltr_rp_ce_nograph_test_v1
  # S5: entity context for the cross-encoder, on queries with a relevant document in another script.
  run src.benchmark.subsets cross_script --split test
  ev --name test_ctx_v1 --queries data/queries/test_v1_cross_script.tsv --runs "$R/bge_reranker_rp_test_v1.trec" \
    "$R/bge_reranker_rp_ctx_test_v1.trec" --baseline bge_reranker_rp_test_v1
  # S9: repaired vs raw on the queries the repairs touch (scored only if there are at least two).
  run src.benchmark.subsets repair --split test
  if [ "$(wc -l < data/queries/test_v1_repair.tsv)" -ge 2 ]; then
    ev --name test_repair_v1 --queries data/queries/test_v1_repair.tsv --runs "$R/ppr_rp_raw_hub0_test_v1.trec" \
      "$R/ppr_rp_hub0_test_v1.trec" --baseline ppr_rp_raw_hub0_test_v1
  fi
  # S10: facts as text vs as graph, and both.
  for m in "nDCG@10" "R(rel=2)@100"; do
    [ "$m" = "nDCG@10" ] && name=test_facets_v1 || name=test_facets_recall_v1
    ev --name "$name" --queries "$Q" --runs "$R/bge_m3_all_test_v1.trec" "$R/bge_m3_all_facets_test_v1.trec" \
      "$R/rrf_text_test_v1.trec" "$R/rrf_facets_test_v1.trec" "$R/rrf_rp_hub0_test_v1.trec" \
      "$R/rrf_facets_rp_hub0_test_v1.trec" --baseline rrf_facets_test_v1 --test-measure "$m"
  done
  ev --name test_facets_vs_graph_v1 --queries "$Q" --runs "$R/rrf_rp_hub0_test_v1.trec" \
    "$R/rrf_facets_rp_hub0_test_v1.trec" --baseline rrf_rp_hub0_test_v1 --test-measure "R(rel=2)@100"
  # S11: the cross-encoder over graph-including vs text-only candidates, by tier.
  ev --name test_ce_reach_v1 --queries "$Q" --runs "$R/bge_reranker_text_test_v1.trec" "$R/bge_reranker_rp_test_v1.trec" \
    --baseline bge_reranker_text_test_v1
  run src.benchmark.tier_analysis --name test_ce_reach_v1 --queries data/queries/test_v1.jsonl \
    --graph bge_reranker_rp_test_v1 --text bge_reranker_text_test_v1
  # S12: region and period seeds vs entity seeds, same hub power.
  ev --name test_seeding_v1 --queries "$Q" --runs "$R/ppr_hub0_test_v1.trec" "$R/ppr_rp_hub0_test_v1.trec" \
    --baseline ppr_hub0_test_v1
  # S7: the two blind validation sheets, from the systems' runs (no oracle, no translated duplicates of a query).
  # shellcheck disable=SC2086
  [ -f data/judging/validation_author_v1.csv ] || run src.benchmark.validation sheet --judge author --runs $systems
  # shellcheck disable=SC2086
  [ -f data/judging/validation_second_v1.csv ] || run src.benchmark.validation sheet --judge second --runs $systems
  # The findings report, its figures and the README's results section, from the files written above.
  run src.benchmark.findings --split test --readme
  # Post hoc, exploratory: H1-H6 at relevance from grade 1 and from grade 3 (the frozen level is checked to match),
  # where the graph lens wins and loses against BM25 (fixed rules, cases chosen by rule),
  # and what the study cost (latency is measured separately with --latency, on the machine that serves the demo).
  run src.benchmark.sensitivity --split test
  run src.benchmark.error_analysis --split test
  # Decision 0046: the router's rule is fitted on dev and written to a file, then applied to test.
  run src.benchmark.seed_specificity fit --split dev
  run src.benchmark.seed_specificity apply --split test
  run src.graph.repair_report
  run src.benchmark.costs
fi
echo "== $(date +%H:%M) test evaluation done ($PART)"
