"""Exploratory (decision 0046): does the specificity of a query's seeds predict when the graph lens beats BM25, and can
a router built on it choose between them per query?

The error analysis (src.benchmark.error_analysis) found the graph lens wins only where a relevant document sits
close to the seeds among few others. That used the relevance labels. This asks the same of a measure that needs no
labels and is known before anything is retrieved, the size of the seeds' neighbourhood:

    N1, N2   documents within one and within two steps of the query's region-and-period seeds (same graph and
             seeds as the run ppr_rp_hub0); a query without seeds has no neighbourhood

Two steps, kept apart so the test split is used once with everything fixed:

    fit    --split dev    Spearman correlation of log(1 + N) with the per-query NDCG@10 difference (graph - BM25),
                          then a router: the graph's ranking when N <= threshold, BM25's otherwise (and always BM25
                          without seeds). The measure (N1 or N2) and the threshold are chosen on dev by the routed
                          mean NDCG@10; ties go to the smaller threshold. Writes the rule to
                          results/benchmark/seed_specificity_rule_v1.json.
    apply  --split test   reads the rule, reports the correlation and the routed system against BM25 and against the
                          graph (paired randomization tests, Holm across the two), plus the per-query best of the two
                          as a ceiling that no router can pass.

A routed query takes one system's whole ranking, so its NDCG@10 is that system's value for the query; no new run is
needed. Prior work: query performance prediction (Cronen-Townsend et al. 2002; Carmel and Yom-Tov 2010) predicts
difficulty for text retrieval; hub bias in PageRank-based retrieval is described by CatRAG (arXiv 2602.01965) and an
analysis of HippoRAG (arXiv 2503.04338); adaptive routing between retrievers by Adaptive-RAG (Jeong et al. 2024). Using seed-neighbourhood size as a
label-free predictor for graph versus text is what this module adds.

Usage:
    uv run python -m src.benchmark.seed_specificity fit --split dev
    uv run python -m src.benchmark.seed_specificity apply --split test
Output:
    results/benchmark/seed_specificity_rule_v1.json (fit), seed_specificity_<split>_v1.json and .md
"""

import argparse
import csv
import json
from datetime import UTC, datetime

import numpy as np

from src.benchmark.error_analysis import adjacency, distances
from src.benchmark.evaluate import RESAMPLES, SEED, holm, interval, paired_test
from src.benchmark.tier_analysis import read_per_query
from src.corpus.wikimedia import ROOT
from src.graph_retrieval.ppr import load_graph, parse_seeds

RESULTS = ROOT / "results/benchmark"
RULE = RESULTS / "seed_specificity_rule_v1.json"
GRAPH, TEXT = "ppr_rp_hub0", "bm25"
MEASURES = ("N1", "N2")


def neighbourhoods(split: str) -> dict[str, dict[str, int | None]]:
    """N1 and N2 for every query of the split (None for a query without seeds)."""
    ids, is_doc_list, pairs = load_graph()
    is_doc = dict(zip(ids, is_doc_list, strict=True))
    adj = adjacency(pairs)
    out = {}
    for row in csv.reader(open(ROOT / f"data/queries/{split}_v1_rp_seeds.tsv", encoding="utf-8"), delimiter="\t"):
        if not row:
            continue
        seeds = list(parse_seeds(row[1])) if len(row) > 1 and row[1] else []
        if not seeds:
            out[row[0]] = {"N1": None, "N2": None}
            continue
        dist = distances(adj, seeds, limit=2)
        docs = [k for n, k in dist.items() if is_doc.get(n)]
        out[row[0]] = {"N1": sum(1 for k in docs if k <= 1), "N2": len(docs)}
    return out


def scores(split: str) -> tuple[dict[str, float], dict[str, float]]:
    ndcg = read_per_query(RESULTS / f"{split}_v1/per_query.tsv")
    return ndcg[f"{GRAPH}_{split}_v1"], ndcg[f"{TEXT}_{split}_v1"]


def routed(graph: dict, text: dict, sizes: dict, measure: str, threshold: float) -> dict[str, float]:
    out = {}
    for q in graph:
        n = sizes.get(q, {}).get(measure)
        out[q] = graph[q] if n is not None and n <= threshold else text[q]
    return out


def correlation(graph: dict, text: dict, sizes: dict, measure: str) -> dict:
    """Spearman's rho of log(1 + N) with graph - BM25, on queries with seeds; two-sided permutation p-value."""
    from scipy.stats import permutation_test, spearmanr

    qs = [q for q in sorted(graph) if sizes.get(q, {}).get(measure) is not None]
    x = np.log1p([sizes[q][measure] for q in qs])
    y = np.array([graph[q] - text[q] for q in qs])
    rho = float(spearmanr(x, y)[0])  # type: ignore[arg-type]  # scipy types the result loosely
    res = permutation_test((x,), lambda a: spearmanr(a, y)[0], permutation_type="pairings",
                           n_resamples=RESAMPLES, alternative="two-sided", rng=SEED)  # fmt: skip
    return {"measure": measure, "queries": len(qs), "spearman_rho": rho, "p": float(res.pvalue)}


def fit(split: str) -> dict:
    graph, text = scores(split)
    sizes = neighbourhoods(split)
    best = None
    for m in MEASURES:
        values = sorted({n for q, v in sizes.items() if q in graph and (n := v[m]) is not None})
        for t in [-1, *values]:  # -1: never the graph
            mean = float(np.mean(list(routed(graph, text, sizes, m, t).values())))
            if best is None or mean > best["routed_mean"] + 1e-12:
                best = {"measure": m, "threshold": t, "routed_mean": mean}
    assert best is not None  # MEASURES is not empty, and -1 is always tried
    rule = {"fitted": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "split": split, "graph_run": GRAPH,
            "text_run": TEXT, **best, "bm25_mean": float(np.mean(list(text.values()))),
            "graph_mean": float(np.mean(list(graph.values()))),
            "correlations": [correlation(graph, text, sizes, m) for m in MEASURES]}  # fmt: skip
    RULE.write_text(json.dumps(rule, indent=2) + "\n")
    return rule


def apply(split: str) -> dict:
    rule = json.loads(RULE.read_text())
    if rule["split"] == split:
        raise SystemExit("apply the rule to a split other than the one it was fitted on")
    graph, text = scores(split)
    sizes = neighbourhoods(split)
    route = routed(graph, text, sizes, rule["measure"], rule["threshold"])
    qs = sorted(graph)
    r, g, t = (np.array([d[q] for q in qs]) for d in (route, graph, text))
    tests = []
    for name, base in (("routed - BM25", t), ("routed - graph", g)):
        tests.append({"comparison": name, "difference": float((r - base).mean()), "ci95": list(interval(r - base)),
                      "p": paired_test(r, base)})  # fmt: skip
    for row, adj in zip(tests, holm([x["p"] for x in tests]), strict=True):
        row["p_holm"] = adj
    to_graph = sum(1 for q in qs if route[q] == graph[q] and sizes.get(q, {}).get(rule["measure"]) is not None
                   and sizes[q][rule["measure"]] <= rule["threshold"])  # fmt: skip
    return {"generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "split": split,
            "status": "exploratory, post hoc; rule fitted on dev before this split was scored with it", "rule": rule,
            "queries": len(qs), "routed_to_graph": to_graph,
            "means": {"BM25": float(t.mean()), "graph": float(g.mean()), "routed": float(r.mean()),
                      "ceiling (per-query best)": float(np.maximum(g, t).mean())},
            "tests": tests, "correlations": [correlation(graph, text, sizes, m) for m in MEASURES],
            "settings": {"resamples": RESAMPLES, "seed": SEED}}  # fmt: skip


def markdown(r: dict) -> str:
    rule = r["rule"]
    lines = [f"# Seed specificity: predicting when the graph beats BM25 ({r['split']}, exploratory)", "",
             f"Generated {r['generated'][:10]} by `src/benchmark/seed_specificity.py`; do not edit by hand. "
             "Post hoc (decision 0046): not part of the frozen analysis plan. The rule was fitted on "
             f"{rule['split']} on {rule['fitted'][:10]} and written to `results/benchmark/seed_specificity_rule_v1.json` "
             "before it was applied here.", "",
             f"**Rule (from {rule['split']}):** use the graph's ranking when {rule['measure']} <= {rule['threshold']} "
             f"documents, BM25's otherwise and whenever the query has no seeds. N1 / N2 = documents within one / two "
             "steps of the seeds.", "",
             "## Does neighbourhood size predict the graph's advantage?", "",
             "| Split | Measure | Queries with seeds | Spearman rho, log(1+N) vs graph - BM25 | p |",
             "| --- | --- | --- | --- | --- |"]  # fmt: skip
    for split, rows in ((rule["split"], rule["correlations"]), (r["split"], r["correlations"])):
        for c in rows:
            lines.append(f"| {split} | {c['measure']} | {c['queries']} | {c['spearman_rho']:+.3f} | {c['p']:.4f} |")
    lines += ["", f"## The router on {r['split']} ({r['queries']} scored queries, {r['routed_to_graph']} routed to the graph)", "",
              "| System | NDCG@10 |", "| --- | --- |"]  # fmt: skip
    for k, v in r["means"].items():
        lines.append(f"| {k} | {v:.3f} |")
    lines += ["", "| Comparison | Difference [95% CI] | p | p (Holm, 2) |", "| --- | --- | --- | --- |"]
    for x in r["tests"]:
        lines.append(f"| {x['comparison']} | {x['difference']:+.3f} [{x['ci95'][0]:+.3f}, {x['ci95'][1]:+.3f}] | "
                     f"{x['p']:.4f} | {x['p_holm']:.4f} |")  # fmt: skip
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["fit", "apply"])
    p.add_argument("--split", required=True, choices=["dev", "test"])
    a = p.parse_args()
    if a.step == "fit":
        rule = fit(a.split)
        print(json.dumps({k: rule[k] for k in ("measure", "threshold", "routed_mean", "bm25_mean", "graph_mean")}))
        return
    r = apply(a.split)
    out = RESULTS / f"seed_specificity_{a.split}_v1"
    out.with_suffix(".json").write_text(json.dumps(r, indent=2) + "\n")
    out.with_suffix(".md").write_text(markdown(r))
    print(f"wrote {out.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
