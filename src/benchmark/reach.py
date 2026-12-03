"""Reach across languages: relevant documents in another language than the query (analysis plan S2, decision 0039).

For each query with at least one relevant document (grade 2 or higher) whose language differs from the query's,
the share of those documents each run returns in its top 100. Two runs are compared over those queries with the
evaluation's paired randomization test and bootstrap intervals (same settings as src.benchmark.evaluate).

Usage:
    uv run python -m src.benchmark.reach --split dev --qrels data/qrels/dev_v1.qrels \
        --runs results/retrieval/runs/rrf_text_dev_v1.trec results/retrieval/runs/rrf_rp_hub0_dev_v1.trec
Output:
    results/benchmark/reach_<split>_<run a>_vs_<run b>.json
"""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from src.benchmark.evaluate import interval, paired_test
from src.corpus.wikimedia import ROOT

RECORDS = ROOT / "data/corpus_v1/records.jsonl.gz"
DEPTH = 100
RELEVANT_FROM = 2


def top(path: Path, depth: int = DEPTH) -> dict[str, set[str]]:
    hits: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for line in path.open(encoding="utf-8"):
        q, _, d, rank, *_ = line.split()
        hits[q].append((int(rank), d))
    return {q: {d for _, d in sorted(h)[:depth]} for q, h in hits.items()}


def cross_language_relevant(qrels: Path, query_lang: dict[str, str], doc_lang: dict[str, str]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for line in qrels.open(encoding="utf-8"):
        q, _, d, grade = line.split()
        if int(grade) >= RELEVANT_FROM and q in query_lang and doc_lang.get(d) and doc_lang[d] != query_lang[q]:
            out[q].add(d)
    return out


def shares(relevant: dict[str, set[str]], run: dict[str, set[str]]) -> dict[str, float]:
    return {q: len(docs & run.get(q, set())) / len(docs) for q, docs in relevant.items()}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="dev")
    p.add_argument("--qrels", type=Path, required=True)
    p.add_argument("--runs", type=Path, nargs=2, required=True, help="the run without, then the run with, the graph")
    a = p.parse_args()
    query_lang = {
        (q := json.loads(line))["qid"]: q["language"]
        for line in (ROOT / f"data/queries/{a.split}_v1.jsonl").open(encoding="utf-8")
    }
    wanted = set()
    for line in a.qrels.open(encoding="utf-8"):
        wanted.add(line.split()[2])
    doc_lang = {}
    for line in gzip.open(RECORDS, "rt", encoding="utf-8"):
        r = json.loads(line)
        if r["id"] in wanted:
            doc_lang[r["id"]] = r["language"]
    relevant = cross_language_relevant(a.qrels, query_lang, doc_lang)
    qids = sorted(relevant)
    base, other = (shares(relevant, top(path)) for path in a.runs)
    x, y = np.array([base[q] for q in qids]), np.array([other[q] for q in qids])
    names = [path.stem for path in a.runs]
    report = {
        "split": a.split,
        "queries_with_cross_language_relevant": len(qids),
        "by_query_language": {lang: sum(query_lang[q] == lang for q in qids) for lang in sorted(set(query_lang.values()))},
        "runs": {names[0]: {"mean": float(x.mean()) if len(x) else None, "ci95": interval(x) if len(x) > 1 else None},
                 names[1]: {"mean": float(y.mean()) if len(y) else None, "ci95": interval(y) if len(y) > 1 else None}},
        "difference": float((y - x).mean()) if len(x) else None,
        "p": paired_test(y, x) if len(x) > 1 else None,
        "per_query": {q: {names[0]: base[q], names[1]: other[q], "relevant": len(relevant[q])} for q in qids},
    }  # fmt: skip
    out = ROOT / "results/benchmark" / f"reach_{a.split}_{names[0]}_vs_{names[1]}.json"
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "per_query"}, indent=1))


if __name__ == "__main__":
    main()
