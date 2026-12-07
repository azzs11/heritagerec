#!/usr/bin/env bash
# Link prediction, decision 0047 (post hoc and exploratory). Phase A: the benchmark on the graph alone. Phase B: the
# embedding model as a retrieval run (kge_rp) and its predicted edges as a PageRank layer, chosen on dev, then
# applied to test once. New top-10 documents are pooled and judged with the same judge and prompt.
#
# Usage: BUDGET=1 bash scripts/run_link_prediction.sh [phase_a|dev|test|rules_dev|rules_test|repair_dev|repair_test]
# rules_*: the AnyBURL completion layers (src/graph/rule_prediction.py layer), chosen on dev, test once (0047 addendum).
set -euo pipefail
cd "$(dirname "$0")/.."

PART=${1:?give phase_a, dev, test, rules_dev, rules_test, repair_dev or repair_test}
BUDGET=${BUDGET:-1}
R=results/retrieval/runs
SIZES="500 1000 2000"
run() { echo "== $(date +%H:%M) $*"; uv run python -u -m "$@"; }

if [ "$PART" = phase_a ]; then
  run src.graph.link_prediction split
  run src.graph.link_prediction baselines
  run src.graph.link_prediction train
  run src.graph.link_prediction report
  exit 0
fi

graph_runs() {  # $1 = split, $2 = layer sizes
  local s=$1
  run src.graph_retrieval.kge run --queries "data/queries/${s}_v1_rp_seeds.tsv" --name "kge_rp_${s}_v1"
  run src.retrieval.fusion --name "rrf_kge_${s}_v1" --runs "$R/bm25_${s}_v1.trec" "$R/bge_m3_all_${s}_v1.trec" \
    "$R/kge_rp_${s}_v1.trec"
  for n in $2; do
    run src.graph_retrieval.ppr --queries "data/queries/${s}_v1_rp_seeds.tsv" --layers "predicted_n${n}" \
      --name "ppr_rp_hub0_p${n}_${s}_v1" --hub-power 0
    run src.retrieval.fusion --name "rrf_rp_hub0_p${n}_${s}_v1" --runs "$R/bm25_${s}_v1.trec" \
      "$R/bge_m3_all_${s}_v1.trec" "$R/ppr_rp_hub0_p${n}_${s}_v1.trec"
  done
}

judge() {
  # Pooling and qrels rewrite files the frozen results rest on. They are set aside, the new judgements are written to
  # their own files (<split>_kge_*), and the originals are put back byte for byte.
  local s=$1 keep=.kge_judge_backup
  # One judging at a time: two runs of this script would set aside and restore the same files.
  until mkdir .judge_lock 2>/dev/null; do sleep 30; done
  trap 'rmdir .judge_lock 2>/dev/null' EXIT
  local files="data/judging/${s}_pool_v1.jsonl results/judging/${s}_pool_v1.json results/judging/${s}_judgements_v1.jsonl data/qrels/${s}_v1.qrels"
  mkdir -p "$keep"
  for f in $files; do cp "$f" "$keep/$(basename "$f")"; done
  local before
  before=$(wc -l < "results/judging/${s}_judgements_v1.jsonl")
  run src.benchmark.judging pool --split "$s"
  run src.benchmark.judge_api --split "$s" --max-usd "$BUDGET"
  run src.benchmark.judging qrels --split "$s"
  tail -n +"$((before + 1))" "results/judging/${s}_judgements_v1.jsonl" >> "results/judging/${s}_kge_judgements_v1.jsonl"
  cp "data/qrels/${s}_v1.qrels" "data/qrels/${s}_kge_v1.qrels"
  cp "data/judging/${s}_pool_v1.jsonl" "data/judging/${s}_kge_pool_v1.jsonl"
  cp "results/judging/${s}_pool_v1.json" "results/judging/${s}_kge_pool_v1.json"
  for f in $files; do cp "$keep/$(basename "$f")" "$f"; done
  rm -r "$keep"
  rmdir .judge_lock
}

evaluate() {  # $1 = split, $2 = layer sizes
  local s=$1 graph fused
  graph="$R/ppr_rp_hub0_${s}_v1.trec $R/kge_rp_${s}_v1.trec"
  fused="$R/rrf_rp_hub0_${s}_v1.trec $R/rrf_text_${s}_v1.trec $R/rrf_kge_${s}_v1.trec"
  for n in $2; do
    graph="$graph $R/ppr_rp_hub0_p${n}_${s}_v1.trec"
    fused="$fused $R/rrf_rp_hub0_p${n}_${s}_v1.trec"
  done
  # shellcheck disable=SC2086
  run src.benchmark.evaluate --name "${s}_kge_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs $graph "$R/bm25_${s}_v1.trec" --baseline "ppr_rp_hub0_${s}_v1"
  # shellcheck disable=SC2086
  run src.benchmark.evaluate --name "${s}_kge_reach_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs $fused --baseline "rrf_rp_hub0_${s}_v1" --test-measure "R(rel=2)@100"
}

if [ "$PART" = dev ]; then
  run src.graph_retrieval.kge train
  run src.graph_retrieval.kge predict --top $SIZES
  graph_runs dev "$SIZES"
  judge dev
  evaluate dev "$SIZES"
  run src.graph_retrieval.kge choose  # fixes the layer size for test from dev only
fi

if [ "$PART" = test ]; then
  n=$(uv run python -c "import json; print(json.load(open('results/graph/predicted_rule_v1.json'))['chosen_n'])")
  sizes=$([ "$n" = 0 ] && echo "" || echo "$n")
  graph_runs test "$sizes"
  judge test
  evaluate test "$sizes"
  run src.benchmark.tier_analysis --name test_kge_v1 --queries data/queries/test_v1.jsonl --graph kge_rp_test_v1 \
    --text ppr_rp_hub0_test_v1
  run src.graph_retrieval.kge sheet
fi

RULE_LAYERS="predicted_rules_c05 predicted_rules_c20 predicted_rules_c30"
RULE_CHOICE=results/graph/predicted_rules_choice_v1.json

rules_runs() {  # $1 = split, $2 = layers
  local s=$1
  for l in $2; do
    run src.graph_retrieval.ppr --queries "data/queries/${s}_v1_rp_seeds.tsv" --layers "$l" \
      --name "ppr_rp_hub0_${l}_${s}_v1" --hub-power 0
    run src.retrieval.fusion --name "rrf_rp_hub0_${l}_${s}_v1" --runs "$R/bm25_${s}_v1.trec" \
      "$R/bge_m3_all_${s}_v1.trec" "$R/ppr_rp_hub0_${l}_${s}_v1.trec"
  done
}

rules_evaluate() {  # $1 = split, $2 = layers, $3 = name (default rules)
  local s=$1 n=${3:-rules} graph="$R/ppr_rp_hub0_${1}_v1.trec" fused="$R/rrf_rp_hub0_${1}_v1.trec"
  for l in $2; do
    graph="$graph $R/ppr_rp_hub0_${l}_${s}_v1.trec"
    fused="$fused $R/rrf_rp_hub0_${l}_${s}_v1.trec"
  done
  # shellcheck disable=SC2086
  run src.benchmark.evaluate --name "${s}_${n}_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs $graph "$R/bm25_${s}_v1.trec" --baseline "ppr_rp_hub0_${s}_v1"
  # shellcheck disable=SC2086
  run src.benchmark.evaluate --name "${s}_${n}_reach_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs $fused --baseline "rrf_rp_hub0_${s}_v1" --test-measure "R(rel=2)@100"
}

if [ "$PART" = rules_dev ]; then
  run src.graph.rule_prediction layer
  rules_runs dev "$RULE_LAYERS"
  judge dev
  rules_evaluate dev "$RULE_LAYERS"
  # The layer for test, from dev only: highest PageRank nDCG@10 above no layer; ties to the stricter threshold.
  uv run python - "$RULE_CHOICE" <<'PY'
import json, sys
s = json.load(open("results/benchmark/dev_rules_v1/summary.json"))["systems"]
score = lambda k: s[k]["measures"]["nDCG@10"]["mean"]
base = score("ppr_rp_hub0_dev_v1")
layers = {k[len("ppr_rp_hub0_"):-len("_dev_v1")]: score(k) for k in s if k.startswith("ppr_rp_hub0_predicted_rules")}
best = max(sorted(layers, reverse=True), key=lambda l: layers[l]) if layers else ""
choice = {"rule": "highest dev nDCG@10 of PageRank with the layer; ties to the stricter threshold; none if no gain",
          "dev_ndcg10_without_layer": base, "dev_ndcg10_by_layer": layers,
          "chosen": best if best and layers[best] > base else ""}
open(sys.argv[1], "w").write(json.dumps(choice, indent=2) + "\n")
print(json.dumps(choice))
PY
fi

if [ "$PART" = rules_test ]; then
  l=$(uv run python -c "import json; print(json.load(open('$RULE_CHOICE'))['chosen'])")
  rules_runs test "$l"
  judge test
  rules_evaluate test "$l"
fi

# repair_*: the "located in" edges the connector rule lost, restored from Wikidata's own chains (path_repair.py).
# Reach on dev is measured first; the rule for test, fixed before the dev run: the layer goes to test only if PageRank
# with it scores higher dev nDCG@10 than without.
REPAIR_CHOICE=results/graph/repaired_p131_choice_v1.json
if [ "$PART" = repair_dev ]; then
  run src.graph.path_repair layer
  run src.graph.path_repair reach --layers repaired_p131 predicted_rules_c05 predicted_n2000
  rules_runs dev repaired_p131
  judge dev
  rules_evaluate dev repaired_p131 pathrepair
  uv run python - "$REPAIR_CHOICE" <<'PY'
import json, sys
s = json.load(open("results/benchmark/dev_pathrepair_v1/summary.json"))["systems"]
score = lambda k: s[k]["measures"]["nDCG@10"]["mean"]
base, with_layer = score("ppr_rp_hub0_dev_v1"), score("ppr_rp_hub0_repaired_p131_dev_v1")
choice = {"rule": "the layer goes to test only if PageRank with it has higher dev nDCG@10",
          "dev_ndcg10_without_layer": base, "dev_ndcg10_with_layer": with_layer,
          "chosen": "repaired_p131" if with_layer > base else ""}
open(sys.argv[1], "w").write(json.dumps(choice, indent=2) + "\n")
print(json.dumps(choice))
PY
fi

if [ "$PART" = repair_test ]; then
  l=$(uv run python -c "import json; print(json.load(open('$REPAIR_CHOICE'))['chosen'])")
  [ -n "$l" ] || { echo "dev chose no layer: nothing to run on test"; exit 0; }
  rules_runs test "$l"
  judge test
  rules_evaluate test "$l" pathrepair
fi

# repair_hub_dev: the repaired layer under hub down-weighting (degree ** -h), since the repairs hang sites on
# high-degree district and state nodes. Each power is compared with no layer at the same power. Rule for test, fixed
# before the run: a (power, layer) pair goes to test only if it beats both no layer at its power and ppr_rp_hub0 on dev.
if [ "$PART" = repair_hub_dev ]; then
  for h in 0.5 1 2; do
    t=${h/./}
    [ "$h" = 1 ] && base=ppr_rp_dev_v1 || { base=ppr_rp_hub${t}_dev_v1
      run src.graph_retrieval.ppr --queries data/queries/dev_v1_rp_seeds.tsv --name "$base" --hub-power "$h"; }
    run src.graph_retrieval.ppr --queries data/queries/dev_v1_rp_seeds.tsv --layers repaired_p131 \
      --name "ppr_rp_hub${t}_repaired_p131_dev_v1" --hub-power "$h"
  done
  judge dev
  for h in 0.5 1 2; do
    t=${h/./}
    [ "$h" = 1 ] && base=ppr_rp_dev_v1 || base=ppr_rp_hub${t}_dev_v1
    run src.benchmark.evaluate --name "dev_repair_hub${t}_v1" --split dev --qrels data/qrels/dev_kge_v1.qrels \
      --queries data/queries/dev_v1.tsv --runs "$R/$base.trec" "$R/ppr_rp_hub${t}_repaired_p131_dev_v1.trec" \
      "$R/ppr_rp_hub0_dev_v1.trec" --baseline "$base"
  done
fi

# repair_hub_test: the dev choice of repair_hub_dev (results/graph/repaired_hub_choice_v1.json), run on test once.
if [ "$PART" = repair_hub_test ]; then
  h=$(uv run python -c "import json; print(json.load(open('results/graph/repaired_hub_choice_v1.json'))['hub_power'])")
  t=${h/./}
  [ "$h" = 1 ] && base=ppr_rp_test_v1 || { base=ppr_rp_hub${t}_test_v1
    run src.graph_retrieval.ppr --queries data/queries/test_v1_rp_seeds.tsv --name "$base" --hub-power "$h"; }
  run src.graph_retrieval.ppr --queries data/queries/test_v1_rp_seeds.tsv --layers repaired_p131 \
    --name "ppr_rp_hub${t}_repaired_p131_test_v1" --hub-power "$h"
  judge test
  run src.benchmark.evaluate --name "test_repair_hub${t}_v1" --split test --qrels data/qrels/test_kge_v1.qrels \
    --queries data/queries/test_v1.tsv --runs "$R/$base.trec" "$R/ppr_rp_hub${t}_repaired_p131_test_v1.trec" \
    "$R/ppr_rp_hub0_test_v1.trec" "$R/bm25_test_v1.trec" --baseline "$base"
fi

# kge2_*: B1 (the embedding model as a retrieval run) with the best Phase A v2 model, run only when its validation
# MRR beats v1's best (0047 addendum). Its model is kept apart from v1's.
if [ "$PART" = kge2_dev ] || [ "$PART" = kge2_test ]; then
  s=${PART#kge2_}
  export KGE_PROTOCOL=v2 KGE_DIR=${KGE2_DIR:-$HOME/heritagerec_embeddings/kge_v2}
  [ "$s" = dev ] && run src.graph_retrieval.kge train
  run src.graph_retrieval.kge run --queries "data/queries/${s}_v1_rp_seeds.tsv" --name "kge2_rp_${s}_v1"
  run src.retrieval.fusion --name "rrf_kge2_${s}_v1" --runs "$R/bm25_${s}_v1.trec" "$R/bge_m3_all_${s}_v1.trec" \
    "$R/kge2_rp_${s}_v1.trec"
  judge "$s"
  run src.benchmark.evaluate --name "${s}_kge2_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs "$R/ppr_rp_hub0_${s}_v1.trec" "$R/kge_rp_${s}_v1.trec" \
    "$R/kge2_rp_${s}_v1.trec" "$R/bm25_${s}_v1.trec" --baseline "ppr_rp_hub0_${s}_v1"
  run src.benchmark.evaluate --name "${s}_kge2_reach_v1" --split "$s" --qrels "data/qrels/${s}_kge_v1.qrels" \
    --queries "data/queries/${s}_v1.tsv" --runs "$R/rrf_rp_hub0_${s}_v1.trec" "$R/rrf_kge_${s}_v1.trec" \
    "$R/rrf_kge2_${s}_v1.trec" --baseline "rrf_rp_hub0_${s}_v1" --test-measure "R(rel=2)@100"
fi
