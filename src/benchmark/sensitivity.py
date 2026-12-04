"""Exploratory: does the primary family (H1-H6) depend on where relevance starts?

The frozen plan counts a document as relevant from grade 2 ("clearly related"). This reruns the same six tests, with
the same systems, seed, resamples and Holm correction (src.benchmark.primary), at three relevance levels:

    frozen    grades as judged, relevant from 2   (must reproduce results/benchmark/primary_<split>_v1 exactly;
                                                   the script stops if it does not)
    looser    grades as judged, relevant from 1   (more queries become scorable; Recall counts grade-1 documents)
    stricter  grades below 3 set to 0, relevant from 3   (only documents "directly about the query" count)

A level changes which queries are scorable (those with at least one judgement at or above it) and the Recall@100
threshold; under "stricter" NDCG@10 also gives no gain to grades 1 and 2. Labels and runs are the committed ones: no
new judging. This is not in the frozen analysis plan, so it is reported as post hoc and exploratory.

Usage:
    uv run python -m src.benchmark.sensitivity --split test
Output:
    results/benchmark/sensitivity_<split>_v1.json and .md
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import ir_measures
from ir_measures import R, nDCG

from src.benchmark.evaluate import RESAMPLES, SEED, read_query_ids
from src.benchmark.primary import FAMILY, NDCG, RECALL
from src.benchmark.primary import run as run_family
from src.corpus.wikimedia import ROOT

RESULTS = ROOT / "results/benchmark"
RUNS = ROOT / "results/retrieval/runs"
LEVELS = {"frozen": (2, False), "looser": (1, False), "stricter": (3, True)}


def family_runs(split: str) -> dict[str, Path]:
    """The run files H1-H6 compare, by system name."""
    names = set()
    for _, a, b, _, _ in FAMILY:
        for s in (a, b):
            names.add(
                f"{s.removesuffix('_translate')}_translate_{split}_v1"
                if s.endswith("_translate")
                else f"{s}_{split}_v1"
            )
    return {n: RUNS / f"{n}.trec" for n in sorted(names)}


def at_level(qrels: list, start: int, zero_below: bool) -> list:
    if not zero_below:
        return qrels
    return [q._replace(relevance=q.relevance if q.relevance >= start else 0) for q in qrels]


def per_query(qrels: list, run_path: Path, query_ids: list[str], start: int) -> dict[str, dict[str, float]]:
    """NDCG@10 and Recall@100 at this level, keyed by the primary module's measure names; 0 where nothing returned."""
    measures = {NDCG: nDCG @ 10, RECALL: R(rel=start) @ 100}
    wanted = set(query_ids)
    out = {name: dict.fromkeys(query_ids, 0.0) for name in measures}
    run = list(ir_measures.read_trec_run(str(run_path)))
    by_measure = {str(m): name for name, m in measures.items()}
    for m in ir_measures.iter_calc(list(measures.values()), [q for q in qrels if q.query_id in wanted], run):
        if m.query_id in wanted:
            # Six decimals, as src.benchmark.evaluate writes per_query.tsv, so the frozen level matches it exactly.
            out[by_measure[str(m.measure)]][m.query_id] = round(float(m.value), 6)
    return out


def level_rows(split: str, qrels: list, start: int, zero_below: bool, queries: list[dict]) -> tuple[list[dict], dict]:
    graded = at_level(qrels, start, zero_below)
    scorable = {q.query_id for q in graded if q.relevance >= start}
    sets = {
        "all": [q for q in read_query_ids(ROOT / f"data/queries/{split}_v1.tsv") if q in scorable],
        "translate": [q for q in read_query_ids(ROOT / f"data/queries/translate_{split}_v1.tsv") if q in scorable],
    }
    per_measure: dict[str, dict[str, dict[str, float]]] = {NDCG: {}, RECALL: {}}
    for system, path in family_runs(split).items():
        qs = sets["translate"] if "_translate_" in system else sets["all"]
        for measure, values in per_query(graded, path, qs, start).items():
            per_measure[measure][system] = values
    # The untranslated reranker is compared with the translated run on the Hindi and Kannada queries only (H5); the
    # family code takes their common queries, as in the frozen evaluation.
    rows = run_family(per_measure, queries, split)
    return rows, {"scorable_queries": len(sets["all"]), "scorable_translate_queries": len(sets["translate"])}


def check_frozen(rows: list[dict], split: str) -> None:
    frozen = json.loads((RESULTS / f"primary_{split}_v1.json").read_text())["tests"]
    for mine, theirs in zip(rows, frozen, strict=True):
        for key in ("queries", "difference", "p", "p_holm"):
            if abs(float(mine[key]) - float(theirs[key])) > 1e-9:
                raise SystemExit(f"{mine['hypothesis']} {key}: {mine[key]} here, {theirs[key]} in primary_{split}_v1")


def markdown(split: str, result: dict) -> str:
    lines = [f"# Sensitivity of H1-H6 to the relevance level ({split}, exploratory)", "",
             f"Generated {result['generated'][:10]} by `src/benchmark/sensitivity.py` from `data/qrels/{split}_v1.qrels`"
             " and the committed runs; do not edit by hand. Post hoc: not part of the frozen analysis plan. "
             "Each level is its own Holm family of six; the frozen level reproduces "
             f"`results/benchmark/primary_{split}_v1` exactly.", "",
             "| Level | Relevant from | Scorable queries | # | Measure | Queries | Difference [95% CI] | p (Holm) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for level, block in result["levels"].items():
        for r in block["tests"]:
            if "ci95" in r:
                diff = f"{r['difference']:+.3f} [{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}]"
            else:
                diff = f"{r['difference']:+.3f} (groups {r['groups'][0]} / {r['groups'][1]})"
            lines.append(f"| {level} | {block['relevant_from']} | {block['scorable_queries']} | {r['hypothesis']} | "
                         f"{r['measure'].replace('rel=2', 'rel=' + str(block['relevant_from']))} | {r['queries']} | "
                         f"{diff} | {r['p_holm']:.4f} |")  # fmt: skip
    lines += ["", "Direction and significance at 0.05 (Holm), by level:", "",
              "| # | " + " | ".join(result["levels"]) + " |", "| --- |" + " --- |" * len(result["levels"])]  # fmt: skip
    for i, (h, *_rest) in enumerate(FAMILY):
        cells = []
        for block in result["levels"].values():
            r = block["tests"][i]
            sign = "+" if r["difference"] > 0 else "-"
            cells.append(f"{sign}, {'significant' if r['p_holm'] < 0.05 else 'not significant'}")
        lines.append(f"| {h} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="test", choices=["dev", "test"])
    a = p.parse_args()
    qrels = list(ir_measures.read_trec_qrels(str(ROOT / f"data/qrels/{a.split}_v1.qrels")))
    queries = [json.loads(line) for line in open(ROOT / f"data/queries/{a.split}_v1.jsonl", encoding="utf-8")]
    levels = {}
    for level, (start, zero_below) in LEVELS.items():
        rows, counts = level_rows(a.split, qrels, start, zero_below, queries)
        if level == "frozen":
            check_frozen(rows, a.split)
        levels[level] = {"relevant_from": start, "lower_grades_zeroed": zero_below, **counts, "tests": rows}
    result = {"generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "split": a.split,
              "status": "exploratory, post hoc", "ir_measures": ir_measures.__version__,
              "settings": {"resamples": RESAMPLES, "seed": SEED, "correction": "Holm across H1-H6, per level"},
              "levels": levels}  # fmt: skip
    out = RESULTS / f"sensitivity_{a.split}_v1"
    out.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    out.with_suffix(".md").write_text(markdown(a.split, result))
    print(f"wrote {out.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
