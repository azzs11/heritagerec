"""The study's findings on one page, built only from the files the evaluation wrote.

Nothing here computes a retrieval metric or runs a new test: every number is read from the evaluation outputs
(src.benchmark.evaluate, primary, tier_analysis, reach) or, for the one interval those files lack (S4's difference),
computed with the evaluator's own bootstrap. The report says which hypothesis each number belongs to, in the frozen
analysis plan's own words, and whether it is confirmatory (H1-H6, one Holm correction) or secondary.

With --readme the headline section of README.md, between its `results:start` and `results:end` markers, is
replaced by the generated one, so the README never holds a number typed by hand.

Usage:
    uv run python -m src.benchmark.findings --split test [--readme]
Output:
    results/benchmark/findings_<split>_v1.md and .json
    docs/figures/<figure>_<split>_v1.svg (primary tests, systems, reach, coverage tiers)
"""

import argparse
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.benchmark.evaluate import interval
from src.benchmark.tier_analysis import read_per_query
from src.corpus.wikimedia import ROOT

RESULTS = ROOT / "results/benchmark"
FIGURES = ROOT / "docs/figures"
PLAN = ROOT / "docs/plan/analysis_plan.md"
README = ROOT / "README.md"
NDCG, RECALL = "nDCG@10", "R(rel=2)@100"
ALPHA = 0.05
# Direction each primary hypothesis predicts (the plan, Section 1); H1 is two-sided.
PREDICTED = {"H1": 0, "H2": 1, "H3": 1, "H4": 1, "H5": 1, "H6": 1}

# What a reader should call each system; the run names stay in the tables beside them.
NAMES = {
    "bm25": "BM25",
    "bm25_rm3": "BM25 + RM3",
    "bm25_ent_a050": "BM25, entity-expanded",
    "bge_m3_all": "BGE-M3",
    "bge_m3_all_facets": "BGE-M3 over facet text",
    "e5_large": "multilingual-e5-large",
    "minilm_l12_multi": "MiniLM-L12 (multilingual)",
    "minilm_l6": "MiniLM-L6",
    "ppr": "PageRank, entity seeds",
    "ppr_hub0": "PageRank, entity seeds, hubs down",
    "ppr_rp_hub0": "PageRank, region + period seeds",
    "ppr_rp_raw_hub0": "PageRank, region + period seeds, unrepaired graph",
    "rrf": "Fusion: BM25 + BGE-M3 + PageRank",
    "rrf_text": "Fusion: BM25 + BGE-M3",
    "rrf_ent": "Fusion: BM25 + BGE-M3 + entity BM25",
    "rrf_rp_hub0": "Fusion: BM25 + BGE-M3 + graph",
    "rrf_rp_raw_hub0": "Fusion: BM25 + BGE-M3 + unrepaired graph",
    "rrf_facets": "Fusion: BM25 + facet-text BGE-M3",
    "rrf_facets_rp_hub0": "Fusion: BM25 + facet-text BGE-M3 + graph",
    "bge_reranker_rp": "Cross-encoder over graph fusion",
    "bge_reranker_rp_ctx": "Cross-encoder over graph fusion, entity context",
    "bge_reranker_text": "Cross-encoder over text fusion",
    "ltr_rp_ce": "LambdaMART with graph features",
    "ltr_rp_ce_nograph": "LambdaMART without graph features",
}
FAMILIES = [  # (label, colour): the figure palette, checked for colour-blind separation
    ("Words", "#257de0"),
    ("Meaning (dense)", "#f47230"),
    ("Graph", "#00b894"),
    ("Fusion", "#f2a600"),
    ("Reranking", "#6a4ce2"),
]


def base(run: str, split: str) -> str:
    return run.removesuffix(f"_{split}_v1")


def family(name: str) -> str:
    if name.startswith(("bge_reranker", "ltr")):
        return "Reranking"
    if name.startswith("rrf"):
        return "Fusion"
    if name.startswith("ppr"):
        return "Graph"
    if name.startswith("bm25"):
        return "Words"
    return "Meaning (dense)"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def plan_rows() -> dict[str, str]:
    """The plan's own one-line statement of each hypothesis (second column of its tables)."""
    rows = {}
    for line in PLAN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (H\d|S\d+) \| ([^|]+) \| ([^|]+) \|", line)
        if m:
            key = m.group(1)
            rows[key] = (m.group(3) if key.startswith("H") else m.group(2)).strip()
    return rows


def fmt(x: float, signed: bool = False) -> str:
    return f"{x:+.3f}" if signed else f"{x:.3f}"


def pval(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def verdict(h: str, diff: float, p: float) -> str:
    if p >= ALPHA:
        return "not shown"
    if PREDICTED[h] == 0:
        return "differs: graph lower" if diff < 0 else "differs: graph higher"
    return "supported" if diff * PREDICTED[h] > 0 else "opposite direction"


def comparison(summary: dict, system: str, baseline: str) -> dict:
    for c in summary["comparisons"]:
        if c["system"] == system and c["baseline"] == baseline:
            return c
    raise SystemExit(f"no comparison {system} vs {baseline} in {summary['name']}")


def primary(split: str) -> list[dict]:
    rows = load(RESULTS / f"primary_{split}_v1.json")["tests"]
    for r in rows:
        r["verdict"] = verdict(r["hypothesis"], r["difference"], r["p_holm"])
    return rows


def systems(split: str) -> tuple[dict, list[dict]]:
    s = load(RESULTS / f"{split}_v1/summary.json")
    out = []
    for run, v in s["systems"].items():
        name = base(run, split)
        if name.startswith("oracle"):
            continue  # a diagnostic, never a system (decision 0041)
        m = v["measures"]
        out.append({"run": run, "name": NAMES.get(name, name), "family": family(name),
                    "ndcg": m[NDCG]["mean"], "ndcg_ci": m[NDCG]["ci95"],
                    "recall": m[RECALL]["mean"], "recall_ci": m[RECALL]["ci95"]})  # fmt: skip
    return s, sorted(out, key=lambda r: -r["ndcg"])


def diff_interval(evaluation: str, a: str, b: str, measure: str) -> tuple[float, list[float]]:
    values = read_per_query(RESULTS / evaluation / "per_query.tsv", measure)
    qs = sorted(set(values[a]) & set(values[b]))
    d = np.array([values[a][q] - values[b][q] for q in qs])
    return float(d.mean()), list(interval(d))


def secondary(split: str, summary: dict) -> list[dict]:
    """One row per secondary hypothesis: the plan's statement and what the files say."""
    t = f"_{split}_v1"
    rows: list[dict] = []

    def add(key: str, result: str, source: str) -> None:
        rows.append({"key": key, "result": result, "source": source})

    tier = load(RESULTS / f"{split}_reach_v1/tiers_rrf_rp_hub0{t}_vs_rrf_text{t}_recall100.json")
    i = tier["interaction_sparse_vs_rich"]
    add("S1", f"sparse minus rich gain {fmt(i['sparse_minus_rich'], True)} (p {pval(i['p'])}); slope on coverage "
        f"{fmt(tier['regression_on_coverage_score']['slope'], True)} (p {pval(tier['regression_on_coverage_score']['p'])})",
        f"`{split}_reach_v1`")  # fmt: skip

    reach = load(RESULTS / f"reach_{split}_rrf_text{t}_vs_rrf_rp_hub0{t}.json")
    r = reach["runs"]
    add("S2", f"share of other-script relevant documents in the top 100: {fmt(r[f'rrf_text{t}']['mean'])} without graph, "
        f"{fmt(r[f'rrf_rp_hub0{t}']['mean'])} with ({fmt(reach['difference'], True)}, p {pval(reach['p'])}; "
        f"{reach['queries_with_cross_language_relevant']} queries)", f"`reach_{split}_...json`")  # fmt: skip

    o = load(RESULTS / f"{split}_oracle_v1/summary.json")
    parts = []
    for other in ("bm25", "bge_m3_all"):
        c = comparison(o, f"{other}{t}", f"oracle_entity_ppr_hub0{t}")
        parts.append(f"vs {NAMES[other]} {fmt(-c['difference'], True)} (p Holm {pval(c['p_holm'])})")
    add(
        "S3",
        f"PageRank from the target entity (oracle, {o['queries_scored']} queries) " + "; ".join(parts),
        f"`{split}_oracle_v1`",
    )

    stack = load(RESULTS / f"{split}_stack_v1/summary.json")
    c = comparison(stack, f"ltr_rp_ce{t}", f"ltr_rp_ce_nograph{t}")
    d, ci = diff_interval(f"{split}_stack_v1", f"ltr_rp_ce{t}", f"ltr_rp_ce_nograph{t}", NDCG)
    add("S4", f"graph features in LambdaMART {fmt(d, True)} nDCG@10, 95% interval [{fmt(ci[0], True)}, "
        f"{fmt(ci[1], True)}] (p {pval(c['p'])}); the plan reads \"adds little\" only if the interval excludes gains "
        f"above 0.03: {'it does' if ci[1] <= 0.03 else 'it does not'}", f"`{split}_stack_v1`")  # fmt: skip

    ctx = load(RESULTS / f"{split}_ctx_v1/summary.json")
    c = comparison(ctx, f"bge_reranker_rp_ctx{t}", f"bge_reranker_rp{t}")
    add("S5", f"entity context {fmt(c['difference'], True)} nDCG@10 (p {pval(c['p'])}; {ctx['queries_scored']} queries "
        "with a relevant document in another script)", f"`{split}_ctx_v1`")  # fmt: skip

    h1 = load(RESULTS / f"{split}_v1/tiers_ppr_rp_hub0{t}_vs_bm25{t}.json")
    h5 = load(RESULTS / f"{split}_translate_v1/tiers_bge_reranker_rp{t}_vs_bge_m3_all_translate{t}.json")
    add("S6", f"H1's pair: sparse minus rich {fmt(h1['interaction_sparse_vs_rich']['sparse_minus_rich'], True)} "
        f"(p {pval(h1['interaction_sparse_vs_rich']['p'])}); H5's pair: sparse minus rich "
        f"{fmt(h5['interaction_sparse_vs_rich']['sparse_minus_rich'], True)} "
        f"(p {pval(h5['interaction_sparse_vs_rich']['p'])})", f"`{split}_v1`, `{split}_translate_v1` tier files")  # fmt: skip

    agreement = RESULTS / f"validation_{split}_v1.json"
    add("S7", "computed when the two blind validation sheets are filled in" if not agreement.exists()
        else "see the validation report", f"`validation_{split}_v1`")  # fmt: skip

    gaps, scored = len(summary["queries_without_relevant_judgement"]), summary["queries_scored"]
    add("S8", f"{gaps} of {gaps + scored} queries have no document judged relevant in the pooled top 10 "
        "(the deeper diagnostic pool was built on dev only)", f"`{split}_v1`")  # fmt: skip

    repair = ROOT / f"data/queries/{split}_v1_repair.tsv"
    n = sum(1 for line in repair.read_text(encoding="utf-8").splitlines() if line.strip())
    changed = reordered(split)
    add("S9", f"the repairs change the seeds of {n} quer{'y' if n == 1 else 'ies'}, too few for the paired test; "
        f"the repaired graph's dropped edges reorder the PageRank ranking of {changed} queries (exploratory)",
        "`data/queries/..._repair.tsv`, the two run files")  # fmt: skip

    f10 = load(RESULTS / f"{split}_facets_recall_v1/summary.json")
    g = comparison(f10, f"rrf_rp_hub0{t}", f"rrf_facets{t}")
    b = comparison(f10, f"rrf_facets_rp_hub0{t}", f"rrf_facets{t}")
    v = comparison(
        load(RESULTS / f"{split}_facets_vs_graph_v1/summary.json"), f"rrf_facets_rp_hub0{t}", f"rrf_rp_hub0{t}"
    )
    add("S10", f"Recall@100: facts as graph minus facts as text {fmt(g['difference'], True)} (p Holm {pval(g['p_holm'])}); "
        f"both minus text {fmt(b['difference'], True)} (p Holm {pval(b['p_holm'])}); both minus graph "
        f"{fmt(v['difference'], True)} (p {pval(v['p'])})", f"`{split}_facets_*`")  # fmt: skip

    ce = load(RESULTS / f"{split}_ce_reach_v1/summary.json")
    c = comparison(ce, f"bge_reranker_rp{t}", f"bge_reranker_text{t}")
    ti = load(RESULTS / f"{split}_ce_reach_v1/tiers_bge_reranker_rp{t}_vs_bge_reranker_text{t}.json")
    add("S11", f"graph-including minus text-only candidates {fmt(c['difference'], True)} nDCG@10 (p {pval(c['p'])}); "
        f"sparse minus rich {fmt(ti['interaction_sparse_vs_rich']['sparse_minus_rich'], True)} "
        f"(p {pval(ti['interaction_sparse_vs_rich']['p'])})", f"`{split}_ce_reach_v1`")  # fmt: skip

    c = comparison(load(RESULTS / f"{split}_seeding_v1/summary.json"), f"ppr_rp_hub0{t}", f"ppr_hub0{t}")
    add(
        "S12",
        f"region and period seeds minus entity seeds {fmt(c['difference'], True)} nDCG@10 (p {pval(c['p'])})",
        f"`{split}_seeding_v1`",
    )
    add("S13", "dev only, by design (linking-loss table, decision 0041 addendum)", "`results/benchmark/` dev files")
    return rows


def reordered(split: str) -> int:
    """Queries whose PageRank ranking differs between the repaired and the unrepaired graph."""
    runs = ROOT / "results/retrieval/runs"

    def ranking(path: Path) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for line in path.open(encoding="utf-8"):
            q, _, doc, *_ = line.split()
            out.setdefault(q, []).append(doc)
        return out

    a = ranking(runs / f"ppr_rp_hub0_{split}_v1.trec")
    b = ranking(runs / f"ppr_rp_raw_hub0_{split}_v1.trec")
    return sum(1 for q in set(a) | set(b) if a.get(q) != b.get(q))


def judging(split: str) -> dict:
    pool = load(ROOT / f"results/judging/{split}_pool_v1.json")
    cost, n, models = 0.0, 0, set()
    for line in (ROOT / f"results/judging/{split}_judgements_v1.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        cost += r.get("cost_usd") or 0
        n += 1
        models.add(r.get("model"))
    return {"pairs": pool["pairs"], "runs": len(pool["runs"]), "judgements": n, "cost_usd": cost,
            "models": sorted(m for m in models if m)}  # fmt: skip


# Figures --------------------------------------------------------------------------------------------------------


def style():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 10, "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
        "xtick.color": "#666666", "ytick.color": "#191919", "axes.spines.top": False, "axes.spines.right": False,
        "svg.fonttype": "none", "svg.hashsalt": "heritagerec",  # text stays text; ids stay stable between builds
    })  # fmt: skip
    return plt


def figure_primary(rows: list[dict], path: Path) -> None:
    plt = style()
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for i, r in enumerate(reversed(rows)):
        y, d = i, r["difference"]
        if "ci95" in r:
            ax.plot(r["ci95"], [y, y], color="#191919", lw=2, solid_capstyle="round")
        ax.plot([d], [y], "o", ms=8, color="#257de0", mec="white", mew=2)
        ax.annotate(f"{fmt(d, True)}  (p Holm {pval(r['p_holm'])})", (d, y), xytext=(0, 9),
                    textcoords="offset points", ha="center", fontsize=8.5, color="#666666")  # fmt: skip
    ax.axvline(0, color="#999999", lw=1)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{r['hypothesis']}  {r['measure']}" for r in reversed(rows)])
    ax.set_ylim(-0.6, len(rows) - 0.2)
    ax.set_xlabel("difference (system minus baseline; H6: entity minus no-entity gap)")
    ax.set_title("Primary hypotheses on the test queries, one Holm correction", loc="left", fontsize=11)
    ax.grid(axis="x", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)


def figure_bars(rows: list[dict], key: str, label: str, title: str, path: Path, groups=None) -> None:
    """Horizontal bars with intervals; `groups` maps a row to (legend label, colour), by default its family."""
    plt = style()
    from matplotlib.patches import Rectangle

    colours = dict(FAMILIES)
    groups = groups or (lambda r: (r["family"], colours[r["family"]]))
    fig, ax = plt.subplots(figsize=(8, 0.32 * len(rows) + 1.2))
    for i, r in enumerate(reversed(rows)):
        ax.barh(i, r[key], height=0.7, color=groups(r)[1], edgecolor="white", linewidth=2)
        lo, hi = r[f"{key}_ci"]
        ax.plot([lo, hi], [i, i], color="#191919", lw=1.2)
        ax.annotate(fmt(r[key]), (hi, i), xytext=(4, 0), textcoords="offset points", va="center", fontsize=8.5,
                    color="#666666")  # fmt: skip
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["name"] for r in reversed(rows)], fontsize=9)
    ax.set_xlabel(f"{label}: mean, with 95% bootstrap interval")
    ax.set_xlim(0, 1)
    ax.set_title(title, loc="left", fontsize=11)
    seen = dict(groups(r) for r in rows)
    handles = [Rectangle((0, 0), 1, 1, color=c) for c in seen.values()]
    height = 0.32 * len(rows) + 1.2
    fig.legend(handles, list(seen), loc="lower center", ncol=len(seen), frameon=False, fontsize=8.5)
    ax.grid(axis="x", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout(rect=(0, 0.35 / height, 1, 1))
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)


def figure_tiers(split: str, path: Path) -> None:
    t = f"_{split}_v1"
    pairs = [
        (f"{split}_v1/tiers_ppr_rp_hub0{t}_vs_bm25{t}.json", "Graph alone − BM25\n(nDCG@10)"),
        (f"{split}_reach_v1/tiers_rrf_rp_hub0{t}_vs_rrf_text{t}_recall100.json", "Fusion with graph − without\n(Recall@100)"),
        (f"{split}_ce_reach_v1/tiers_bge_reranker_rp{t}_vs_bge_reranker_text{t}.json",
         "Cross-encoder, graph − text candidates\n(nDCG@10)"),
    ]  # fmt: skip
    tiers = ["rich", "sparse", "no entity"]
    plt = style()
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2), sharey=True)
    for ax, (file, title) in zip(axes, pairs):
        by = load(RESULTS / file)["by_tier"]
        for i, tier in enumerate(tiers):
            d = by[tier]["difference"]
            ax.plot(d["ci95"], [i, i], color="#191919", lw=2)
            ax.plot([d["mean"]], [i], "o", ms=8, color="#00b894", mec="white", mew=2)
            ax.annotate(f"{fmt(d['mean'], True)} (n={by[tier]['queries']})", (d["mean"], i), xytext=(0, 9),
                        textcoords="offset points", ha="center", fontsize=8, color="#666666")  # fmt: skip
        ax.axvline(0, color="#999999", lw=1)
        ax.set_title(title, fontsize=9, loc="left")
        ax.grid(axis="x", color="#e6e6e6", lw=0.8)
        ax.set_axisbelow(True)
    axes[0].set_yticks(range(len(tiers)))
    axes[0].set_yticklabels([f"{x} coverage" if x != "no entity" else "no target entity" for x in tiers])
    axes[0].set_ylim(-0.6, len(tiers) - 0.3)
    fig.suptitle("Where the graph helps, by how well Wikidata covers the query's target (secondary: S6, S1, S11)",
                 x=0.01, ha="left", fontsize=10.5)  # fmt: skip
    fig.tight_layout()
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)


# Report ---------------------------------------------------------------------------------------------------------


def commit() -> str:
    return subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()


def headline(split: str, prim: list[dict], rows: list[dict], judged: dict, summary: dict, statements: dict) -> str:
    """The README's results section: the primary table, the best systems, the figures."""
    by = {r["run"]: r for r in rows}
    t = f"_{split}_v1"
    best = rows[0]
    reach = load(RESULTS / f"reach_{split}_rrf_text{t}_vs_rrf_rp_hub0{t}.json")
    facets = comparison(load(RESULTS / f"{split}_facets_recall_v1/summary.json"), f"rrf_rp_hub0{t}", f"rrf_facets{t}")
    lines = [
        f"Test split: {summary['queries_scored']} queries scored ({len(summary['queries_without_relevant_judgement'])} "
        f"had no document judged relevant), {judged['pairs']:,} (query, document) pairs pooled from {judged['runs']} "
        f"runs and judged by {', '.join(judged['models'])} for ${judged['cost_usd']:.2f} in total. Built by "
        f"`src/benchmark/findings.py` from the evaluation files; the full report is "
        f"[`results/benchmark/findings_{split}_v1.md`](results/benchmark/findings_{split}_v1.md).",
        "",
        "| | Hypothesis (frozen analysis plan) | Difference | p (Holm) | Verdict |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in prim:
        lines.append(f"| {r['hypothesis']} | {statements.get(r['hypothesis'], '')} | {fmt(r['difference'], True)} "
                     f"({r['measure']}) | {pval(r['p_holm'])} | {r['verdict']} |")  # fmt: skip
    lines += [
        "",
        f"![Primary hypotheses with 95% intervals](docs/figures/primary_{split}_v1.svg)",
        "",
        f"Best ranking: **{best['name']}**, nDCG@10 {fmt(best['ndcg'])} [{fmt(best['ndcg_ci'][0])}, "
        f"{fmt(best['ndcg_ci'][1])}], against BM25's {fmt(by[f'bm25{t}']['ndcg'])} and BGE-M3's "
        f"{fmt(by[f'bge_m3_all{t}']['ndcg'])}. Graph retrieval alone ranks below BM25, but inside a fusion it reaches "
        f"more relevant documents: Recall@100 {fmt(by[f'rrf_rp_hub0{t}']['recall'])} with the graph against "
        f"{fmt(by[f'rrf_text{t}']['recall'])} without. (LambdaMART is trained by 5-fold cross-validation on the "
        f"test labels, split by query, as the plan sets out.)",
        "",
        f"Two secondary results stand out. Across scripts: of the relevant documents written in another language "
        f"than the query, the fusion's top 100 holds {fmt(reach['runs'][f'rrf_text{t}']['mean'])} without the graph "
        f"and {fmt(reach['runs'][f'rrf_rp_hub0{t}']['mean'])} with it (S2, p {pval(reach['p'])}). And the same "
        f"Wikidata facts reach more as graph structure than written into the passages as text: Recall@100 "
        f"{fmt(facets['difference'], True)} (S10, p Holm {pval(facets['p_holm'])}).",
        "",
        f"![Every system's nDCG@10](docs/figures/systems_{split}_v1.svg)",
        "",
        f"![Recall@100: what each fusion reaches](docs/figures/reach_{split}_v1.svg)",
    ]  # fmt: skip
    routing = RESULTS / f"seed_specificity_{split}_v1.json"
    if routing.exists():
        # Post hoc (decision 0046): the rule was fitted on dev and applied here once; said so in the sentence.
        r = json.loads(routing.read_text(encoding="utf-8"))
        vs_text = next(x for x in r["tests"] if x["comparison"] == "routed - BM25")
        corr = next(c for c in r["correlations"] if c["measure"] == r["rule"]["measure"])
        lines += ["",
                  f"Post hoc, exploratory (decision 0046): how many documents sit one step from a query's seeds, known "
                  f"before anything is retrieved, predicts when the graph beats BM25 (Spearman {corr['spearman_rho']:+.2f}, "
                  f"p {pval(corr['p'])}). A router fitted on the development queries sends {r['routed_to_graph']} of "
                  f"{r['queries']} test queries to the graph and the rest to BM25, and ranks above BM25: nDCG@10 "
                  f"{fmt(vs_text['difference'], True)} [{fmt(vs_text['ci95'][0], True)}, {fmt(vs_text['ci95'][1], True)}], "
                  f"p Holm {pval(vs_text['p_holm'])} ([report](results/benchmark/seed_specificity_{split}_v1.md))."]  # fmt: skip
    return "\n".join(lines)


def report(split: str, prim, rows, sec, judged, summary, statements) -> str:
    lines = [
        f"# Findings: {split} split",
        "",
        f"Generated {datetime.now(UTC).strftime('%Y-%m-%d')} at commit `{commit()}` by `src/benchmark/findings.py` "
        "from the evaluation files in `results/benchmark/`; do not edit by hand. Confirmatory: H1-H6 only, with one "
        "Holm correction across the six (`docs/plan/analysis_plan.md`). Everything else is secondary; post hoc "
        "analyses are labelled as such where they appear.",
        "",
        "## Headline",
        "",
        headline(split, prim, rows, judged, summary, statements)
        .replace("docs/figures/", "../../docs/figures/")
        .replace("](results/", "](../../results/"),
        "",
        "## Every system",
        "",
        "| System | Run | Family | nDCG@10 [95% CI] | Recall@100 [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(f"| {r['name']} | `{r['run']}` | {r['family']} | {fmt(r['ndcg'])} [{fmt(r['ndcg_ci'][0])}, "
                     f"{fmt(r['ndcg_ci'][1])}] | {fmt(r['recall'])} [{fmt(r['recall_ci'][0])}, "
                     f"{fmt(r['recall_ci'][1])}] |")  # fmt: skip
    lines += [
        "",
        "## Secondary hypotheses",
        "",
        "| | Statement (the plan) | Result | Source |",
        "| --- | --- | --- | --- |",
    ]
    for r in sorted(sec, key=lambda r: int(r["key"][1:])):
        lines.append(f"| {r['key']} | {statements.get(r['key'], '')} | {r['result']} | {r['source']} |")
    lines += [
        "",
        f"![Graph minus text by coverage tier](../../docs/figures/tiers_{split}_v1.svg)",
        "",
        "## Judging",
        "",
        f"{judged['judgements']:,} judgements for {judged['pairs']:,} pooled pairs; model "
        f"{', '.join(judged['models'])}; total cost ${judged['cost_usd']:.2f} (from each judgement's recorded cost). "
        "Labels are LLM-judged; the human validation (S7) is reported separately when the sheets are done.",
        "",
    ]  # fmt: skip
    # Post hoc reports, listed only when their file exists; each states its own rules and is labelled exploratory.
    extra = [
        (f"results/benchmark/sensitivity_{split}_v1.md", "H1-H6 with relevance from grade 1 and from grade 3"),
        (f"results/benchmark/error_analysis_{split}_v1.md", "where the graph lens wins and loses, with case studies"),
        (
            f"results/benchmark/seed_specificity_{split}_v1.md",
            "seed specificity predicts when the graph beats BM25; a router fitted on dev (decision 0046)",
        ),
        ("results/graph/repair_quality_v1.md", "graph repair as a quality result (S9)"),
        ("results/benchmark/costs_v1.md", "what the study cost, and query latency"),
    ]
    present = [(path, what) for path, what in extra if (ROOT / path).exists()]
    if present:
        lines += ["## Further analyses (post hoc, exploratory)", ""]
        lines += [f"- [{what}](../../{path})" for path, what in present]
        lines.append("")
    return "\n".join(lines)


def update_readme(section: str) -> None:
    text = README.read_text(encoding="utf-8")
    start, end = "<!-- results:start -->", "<!-- results:end -->"
    if start not in text or end not in text:
        raise SystemExit("README.md has no results:start / results:end markers")
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    README.write_text(f"{head}{start}\n{section}\n{end}{tail}", encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["dev", "test"], default="test")
    p.add_argument("--readme", action="store_true", help="also replace README.md's results section")
    a = p.parse_args()

    statements = plan_rows()
    prim = primary(a.split)
    summary, rows = systems(a.split)
    sec = secondary(a.split, summary)
    judged = judging(a.split)

    FIGURES.mkdir(parents=True, exist_ok=True)
    figure_primary(prim, FIGURES / f"primary_{a.split}_v1.svg")
    main_rows = [r for r in rows if "raw" not in r["run"]]
    figure_bars(main_rows, "ndcg", "nDCG@10", "Ranking quality of every system", FIGURES / f"systems_{a.split}_v1.svg")
    fusions = sorted((r for r in main_rows if r["family"] == "Fusion"), key=lambda r: -r["recall"])

    def with_graph(r: dict) -> tuple[str, str]:
        # rrf_<split>_v1 fuses PageRank from entity seeds; the rp_hub0 fusions use region and period seeds.
        if "rp_hub0" in r["run"] or r["run"].startswith(f"rrf_{a.split}"):
            return "with graph structure", "#00b894"
        return "text only (incl. facts as text, entity names)", "#f2a600"

    figure_bars(fusions, "recall", "Recall@100 (relevant = 2 or 3)", "What each fusion reaches",
                FIGURES / f"reach_{a.split}_v1.svg", groups=with_graph)  # fmt: skip
    figure_tiers(a.split, FIGURES / f"tiers_{a.split}_v1.svg")

    out = RESULTS / f"findings_{a.split}_v1"
    out.with_suffix(".md").write_text(report(a.split, prim, rows, sec, judged, summary, statements), encoding="utf-8")
    # The interface's Results page reads this file, so each hypothesis carries the plan's own statement of it.
    stated = lambda rs, key: [{**r, "statement": statements.get(r[key], "")} for r in rs]  # noqa: E731
    out.with_suffix(".json").write_text(json.dumps({"split": a.split, "primary": stated(prim, "hypothesis"),
                                                    "systems": rows, "secondary": stated(sec, "key"),
                                                    "judging": judged}, indent=2) + "\n", encoding="utf-8")  # fmt: skip
    if a.readme:
        update_readme(headline(a.split, prim, rows, judged, summary, statements))
    print(f"wrote {out.with_suffix('.md').relative_to(ROOT)} and 4 figures in {FIGURES.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
