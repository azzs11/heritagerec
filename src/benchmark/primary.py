"""The primary family of the analysis plan (H1-H6): six tests, one Holm correction.

The six hypotheses use different measures and query sets, so no single evaluation file holds them all. This reads
the per-query values that src.benchmark.evaluate wrote (one or more evaluations, merged by system name), runs each
test as the plan states it, and applies Holm across the six:

    H1  ppr_rp_hub0 vs bm25                              NDCG@10, paired randomization test
    H2  rrf_rp_hub0 vs rrf_text                          Recall@100, paired
    H3  rrf_rp_hub0 vs rrf_ent                           Recall@100, paired
    H4  bge_reranker_rp vs bge_m3_all                    NDCG@10, paired
    H5  bge_reranker_rp vs bge_m3_all_translate          NDCG@10, paired, Hindi and Kannada queries only
    H6  (ppr_rp_hub0 - bm25) on queries with a target entity vs without   NDCG@10, permutation test on the
        difference of the two groups' means

Tests and settings are those of src.benchmark.evaluate and src.benchmark.tier_analysis (same seed and resamples).

Usage:
    uv run python -m src.benchmark.primary --split dev --evals dev_v1 dev_translate_v1 \
        --queries data/queries/dev_v1.jsonl
Output:
    results/benchmark/primary_<split>_v1.json and .md
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.benchmark.evaluate import RESAMPLES, SEED, holm, interval, paired_test
from src.benchmark.tier_analysis import interaction, read_per_query
from src.corpus.wikimedia import ROOT

RESULTS = ROOT / "results/benchmark"
NDCG, RECALL = "nDCG@10", "R(rel=2)@100"
FAMILY = [
    ("H1", "ppr_rp_hub0", "bm25", NDCG, "all"),
    ("H2", "rrf_rp_hub0", "rrf_text", RECALL, "all"),
    ("H3", "rrf_rp_hub0", "rrf_ent", RECALL, "all"),
    ("H4", "bge_reranker_rp", "bge_m3_all", NDCG, "all"),
    ("H5", "bge_reranker_rp", "bge_m3_all_translate", NDCG, "hi_kn"),
    ("H6", "ppr_rp_hub0", "bm25", NDCG, "kind"),
]


def merged(evals: list[str], measure: str) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for name in evals:
        for system, values in read_per_query(RESULTS / name / "per_query.tsv", measure).items():
            out.setdefault(system, {}).update(values)
    return out


def run(per_measure: dict[str, dict], queries: list[dict], split: str) -> list[dict]:
    lang = {q["qid"]: q.get("language", "en") for q in queries}
    has_entity = {q["qid"]: bool(q.get("target_entity")) for q in queries}
    rows = []
    for h, a, b, measure, subset in FAMILY:
        sa, sb = f"{a}_{split}_v1", f"{b}_{split}_v1"
        if b.endswith("_translate"):
            sb = f"{b.removesuffix('_translate')}_translate_{split}_v1"
        values = per_measure[measure]
        for s in (sa, sb):
            if s not in values:
                raise SystemExit(f"{h}: {s} has no per-query values in the evaluations given")
        qs = sorted(set(values[sa]) & set(values[sb]))
        if subset == "hi_kn":
            qs = [q for q in qs if lang.get(q) in ("hi", "kn")]
        x, y = np.array([values[sa][q] for q in qs]), np.array([values[sb][q] for q in qs])
        row = {"hypothesis": h, "system": sa, "baseline": sb, "measure": measure, "queries": len(qs)}
        if subset == "kind":
            d = x - y
            ent = np.array([d[i] for i, q in enumerate(qs) if has_entity.get(q)])
            rest = np.array([d[i] for i, q in enumerate(qs) if not has_entity.get(q)])
            row |= {"statistic": "entity minus no-entity, in the per-query difference",
                    "difference": float(ent.mean() - rest.mean()), "groups": [len(ent), len(rest)],
                    "p": interaction(ent, rest)}  # fmt: skip
        else:
            row |= {"statistic": "mean per-query difference", "difference": float((x - y).mean()),
                    "ci95": list(interval(x - y)), "p": paired_test(x, y)}  # fmt: skip
        rows.append(row)
    for row, adj in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adj
    return rows


def markdown(split: str, rows: list[dict], evals: list[str]) -> str:
    lines = [f"# Primary family (H1-H6), {split}", "",
             f"Generated {datetime.now(UTC).date().isoformat()} by `src/benchmark/primary.py` from "
             + ", ".join(f"`results/benchmark/{e}/per_query.tsv`" for e in evals)
             + "; do not edit by hand. Holm across the six.", "",
             "| # | System | Baseline | Measure | Queries | Difference | p | p (Holm) |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for r in rows:
        diff = f"{r['difference']:+.3f}"
        if "ci95" in r:
            diff += f" [{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}]"
        else:
            diff += f" (groups {r['groups'][0]} / {r['groups'][1]})"
        lines.append(f"| {r['hypothesis']} | {r['system']} | {r['baseline']} | {r['measure']} | {r['queries']} | "
                     f"{diff} | {r['p']:.4f} | {r['p_holm']:.4f} |")  # fmt: skip
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="dev")
    p.add_argument("--evals", nargs="+", required=True, help="evaluation names under results/benchmark/")
    p.add_argument("--queries", type=Path, required=True, help="JSONL with qid, language, target_entity")
    a = p.parse_args()
    per_measure = {m: merged(a.evals, m) for m in (NDCG, RECALL)}
    queries = [json.loads(line) for line in a.queries.open(encoding="utf-8")]
    rows = run(per_measure, queries, a.split)
    out = RESULTS / f"primary_{a.split}_v1"
    result = {"generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "evals": a.evals,
              "settings": {"resamples": RESAMPLES, "seed": SEED, "correction": "Holm across H1-H6"}, "tests": rows}  # fmt: skip
    out.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    out.with_suffix(".md").write_text(markdown(a.split, rows, a.evals))
    print(f"wrote {out.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
