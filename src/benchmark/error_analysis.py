"""Exploratory: where and why the graph lens loses to BM25 on the test queries (H1), and where it wins.

Post hoc, not in the frozen analysis plan. For every scored query this compares the graph run (PageRank from region
and period seeds, ppr_rp_hub0) with BM25 on NDCG@10, then sorts each query by fixed rules, applied in this order:

    no seeds      the linker found no region, period or entity in the query, so the walk has nowhere to start
    off graph     none of the query's relevant documents (grade 2+) is joined to any entity: no walk can reach them
    far           the nearest relevant document is three or more steps from the seeds
    crowded       a relevant document is within two steps, but more than ten documents are at least as close, so
                  the walk spreads over them (hub dilution: the seeds are broad, e.g. a state or a century)
    near          a relevant document is within two steps and at most ten documents are as close

Distances are hop counts over the same graph the run used (core graph, repairs applied, undirected). The same
rules are applied to wins and losses so the two can be compared. Case studies are chosen by rule as well: in each
group, the query with the largest difference in its direction. Nothing is chosen by hand.

Usage:
    uv run python -m src.benchmark.error_analysis --split test
Output:
    results/benchmark/error_analysis_<split>_v1.json and .md
"""

import argparse
import csv
import gzip
import json
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.benchmark.tier_analysis import read_per_query
from src.corpus.wikimedia import ROOT
from src.graph_retrieval.ppr import NODES, load_graph, parse_seeds

RESULTS = ROOT / "results/benchmark"
RUNS = ROOT / "results/retrieval/runs"
GRAPH, TEXT = "ppr_rp_hub0", "bm25"
NEAR, CROWD = 2, 10
GROUPS = ["no seeds", "off graph", "far", "crowded", "near"]


def adjacency(pairs: set[tuple[str, str]]) -> dict[str, list[str]]:
    adj = defaultdict(list)
    for a, b in pairs:
        adj[a].append(b)
        adj[b].append(a)
    return adj


def distances(adj: dict[str, list[str]], seeds: list[str], limit: int = 6) -> dict[str, int]:
    """Hop counts from the nearest seed, up to `limit` steps (further than that counts as far anyway)."""
    dist = {s: 0 for s in seeds if s in adj}
    todo = deque(dist)
    while todo:
        u = todo.popleft()
        if dist[u] >= limit:
            continue
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                todo.append(v)
    return dist


def classify(seeds: list[str], relevant: list[str], adj: dict, is_doc: dict[str, bool]) -> dict:
    """The group a query falls into, with the numbers the rule used."""
    if not seeds:
        return {"group": "no seeds"}
    linked = [d for d in relevant if adj.get(d)]
    if not linked:
        return {"group": "off graph", "relevant": len(relevant)}
    dist = distances(adj, seeds)
    reached = [dist[d] for d in linked if d in dist]
    nearest = min(reached) if reached else None
    out = {"relevant": len(relevant), "relevant_linked": len(linked), "nearest_relevant": nearest}
    if nearest is None or nearest > NEAR:
        return {"group": "far", **out}
    closer = sum(1 for n, k in dist.items() if k <= nearest and is_doc.get(n))
    out["documents_as_close"] = closer
    return {"group": "crowded" if closer > CROWD else "near", **out}


def read_run(path: Path, depth: int = 10) -> dict[str, list[str]]:
    rows = defaultdict(list)
    for line in open(path, encoding="utf-8"):
        q, _, d, rank, score, _ = line.split()
        rows[q].append((float(score), d))
    # trec_eval's order (score, then document id, both descending), as src.benchmark.evaluate counts it.
    return {q: [d for _, d in sorted(r, reverse=True)[:depth]] for q, r in rows.items()}


def labels() -> dict[str, str]:
    out = {}
    for line in gzip.open(NODES, "rt", encoding="utf-8"):
        n = json.loads(line)
        names = n.get("labels") or {}
        out[n["id"]] = names.get("en") or next(iter(names.values()), n["id"])
    return out


def analyse(split: str) -> dict:
    ids, is_doc_list, pairs = load_graph()
    is_doc = dict(zip(ids, is_doc_list, strict=True))
    adj = adjacency(pairs)
    name = labels()

    ndcg = read_per_query(RESULTS / f"{split}_v1/per_query.tsv")
    g, t = ndcg[f"{GRAPH}_{split}_v1"], ndcg[f"{TEXT}_{split}_v1"]
    queries = {q["qid"]: q for q in map(json.loads, open(ROOT / f"data/queries/{split}_v1.jsonl", encoding="utf-8"))}
    seeds = {}
    for row in csv.reader(open(ROOT / f"data/queries/{split}_v1_rp_seeds.tsv", encoding="utf-8"), delimiter="\t"):
        if row:
            seeds[row[0]] = list(parse_seeds(row[1])) if len(row) > 1 and row[1] else []
    grades = defaultdict(dict)
    for line in open(ROOT / f"data/qrels/{split}_v1.qrels", encoding="utf-8"):
        q, _, d, rel = line.split()
        grades[q][d] = int(rel)
    tops = {s: read_run(RUNS / f"{s}_{split}_v1.trec") for s in (GRAPH, TEXT)}

    rows = []
    for q in sorted(set(g) & set(t)):
        relevant = sorted(d for d, r in grades[q].items() if r >= 2)
        info = classify(seeds.get(q, []), relevant, adj, is_doc)
        diff = g[q] - t[q]
        rows.append({"qid": q, "text": queries[q]["text"], "language": queries[q]["language"],
                     "query_type": queries[q]["query_type"], "has_target_entity": bool(queries[q]["target_entity"]),
                     "graph": g[q], "text_score": t[q], "difference": diff,
                     "outcome": "graph wins" if diff > 0 else "graph loses" if diff < 0 else "tie", **info})  # fmt: skip

    table = {}
    for outcome in ("graph loses", "tie", "graph wins"):
        members = [r for r in rows if r["outcome"] == outcome]
        table[outcome] = {grp: sum(1 for r in members if r["group"] == grp) for grp in GROUPS}
        table[outcome]["total"] = len(members)
    by_group = {}
    for grp in GROUPS:
        members = [r for r in rows if r["group"] == grp]
        if members:
            by_group[grp] = {"queries": len(members), "mean_difference": float(np.mean([r["difference"] for r in members])),
                             "graph_mean": float(np.mean([r["graph"] for r in members])),
                             "text_mean": float(np.mean([r["text_score"] for r in members]))}  # fmt: skip
    crowd = [r["documents_as_close"] for r in rows if r["group"] in ("crowded", "near")]

    def case(r: dict) -> dict:
        def show(ds: list[str]) -> list[dict]:
            return [{"doc_id": d, "title": name.get(d, d), "grade": grades[r["qid"]].get(d)} for d in ds[:3]]

        return {**r, "seeds": [name.get(s, s) for s in seeds.get(r["qid"], [])[:8]],
                "seed_count": len(seeds.get(r["qid"], [])), "graph_top3": show(tops[GRAPH].get(r["qid"], [])),
                "text_top3": show(tops[TEXT].get(r["qid"], []))}  # fmt: skip

    cases = []
    for grp in GROUPS:
        losses = [r for r in rows if r["group"] == grp and r["outcome"] == "graph loses"]
        wins = [r for r in rows if r["group"] == grp and r["outcome"] == "graph wins"]
        if losses:
            cases.append(
                {"why": f"largest loss, {grp}", **case(min(losses, key=lambda r: (r["difference"], r["qid"])))}
            )
        if wins:
            cases.append({"why": f"largest win, {grp}", **case(max(wins, key=lambda r: (r["difference"], r["qid"])))})

    return {"generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "split": split,
            "status": "exploratory, post hoc", "graph_run": f"{GRAPH}_{split}_v1", "text_run": f"{TEXT}_{split}_v1",
            "rules": {"near_steps": NEAR, "crowd_documents": CROWD, "relevant_from_grade": 2, "order": GROUPS},
            "outcomes": table, "groups": by_group,
            "documents_as_close_median": float(np.median(crowd)) if crowd else None,
            "queries": rows, "cases": cases}  # fmt: skip


def markdown(r: dict) -> str:
    lines = [f"# Where the graph lens wins and loses ({r['split']}, exploratory)", "",
             f"Generated {r['generated'][:10]} by `src/benchmark/error_analysis.py`; do not edit by hand. Post hoc: "
             "not part of the frozen analysis plan. Graph run `" + r["graph_run"] + "` against `" + r["text_run"]
             + "` on NDCG@10, every scored query. Groups follow fixed rules applied in order (see the module).", "",
             "## Outcome by group", "",
             "| Outcome | " + " | ".join(GROUPS) + " | Total |", "| --- |" + " --- |" * (len(GROUPS) + 1)]  # fmt: skip
    for outcome, counts in r["outcomes"].items():
        lines.append(f"| {outcome} | " + " | ".join(str(counts[g]) for g in GROUPS) + f" | {counts['total']} |")
    lines += [
        "",
        "| Group | Queries | Graph NDCG@10 | BM25 NDCG@10 | Mean difference |",
        "| --- | --- | --- | --- | --- |",
    ]
    for grp, s in r["groups"].items():
        lines.append(
            f"| {grp} | {s['queries']} | {s['graph_mean']:.3f} | {s['text_mean']:.3f} | {s['mean_difference']:+.3f} |"
        )
    if r["documents_as_close_median"] is not None:
        lines += ["", f"Where a relevant document is within {r['rules']['near_steps']} steps, the median number of "
                  f"documents at least as close to the seeds is {r['documents_as_close_median']:.0f}."]  # fmt: skip
    lines += ["", "## Case studies (chosen by rule: the largest difference in each group and direction)", ""]
    for c in r["cases"]:
        lines += [f"### {c['qid']}: {c['why']}", "",
                  f"*{c['text']}* ({c['language']}, {c['query_type']}). Graph {c['graph']:.3f}, BM25 "
                  f"{c['text_score']:.3f} ({c['difference']:+.3f}). Seeds ({c['seed_count']}): "
                  + (", ".join(c["seeds"]) + (" ..." if c["seed_count"] > len(c["seeds"]) else "") if c["seeds"] else "none")
                  + ".", ""]  # fmt: skip
        if "nearest_relevant" in c:
            n = c["nearest_relevant"]
            extra = f"; {c['documents_as_close']} documents as close" if "documents_as_close" in c else ""
            where = "beyond 6 steps" if n is None else f"{n} step{'s' if n != 1 else ''}"
            lines += [
                f"Relevant documents {c['relevant']}, joined to the graph {c['relevant_linked']}; nearest {where}{extra}.",
                "",
            ]
        for label, key in (("Graph top 3", "graph_top3"), ("BM25 top 3", "text_top3")):
            items = "; ".join(
                f"{d['title']} (grade {d['grade'] if d['grade'] is not None else 'unjudged'})" for d in c[key]
            )
            lines.append(f"- {label}: {items or 'nothing returned'}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="test", choices=["dev", "test"])
    a = p.parse_args()
    r = analyse(a.split)
    out = RESULTS / f"error_analysis_{a.split}_v1"
    out.with_suffix(".json").write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out.with_suffix(".md").write_text(markdown(r), encoding="utf-8")
    print(f"wrote {out.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
