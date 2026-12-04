"""Load the benchmark for reuse: queries, relevance labels and runs as plain dictionaries (decision 0011).

The dictionaries have the shapes ranx and ir-measures accept, so evaluating a new system against the benchmark takes
a few lines and no code from this repository beyond this file:

    from ranx import Qrels, Run, evaluate
    from src.benchmark.loader import load_queries, load_run, scored_qrels

    queries = load_queries("test")                  # {"q001": {"text": ..., "language": "en", ...}, ...}
    qrels = Qrels(scored_qrels("test"))             # {"q001": {"artic:109469": 1, ...}, ...}
    run = Run(load_run("bm25_test_v1"))             # {"q001": {"wikipedia:en:...": 12.3, ...}, ...}
    evaluate(qrels, run, "ndcg@10", make_comparable=True)   # 0.446, as in results/benchmark/test_v1

`scored_qrels` keeps the queries the study scores (those with at least one document graded 2 or higher), so the
numbers match the study's reports; `load_qrels` gives every judged pair.

Labels are graded 0-3 by one LLM judge (google/gemma-4-31b-it, prompt v1) and validated against people on a
sample; the study counts a document as relevant from grade 2. Say so when reporting results on them.
"""

import json
from pathlib import Path

from src.corpus.wikimedia import ROOT

QUERIES = ROOT / "data/queries"
QRELS = ROOT / "data/qrels"
RUNS = ROOT / "results/retrieval/runs"


def load_queries(split: str, root: Path = ROOT) -> dict[str, dict]:
    """Every query of the split with its language, type, style, target entity and coverage tier."""
    path = root / "data/queries" / f"{split}_v1.jsonl"
    return {q["qid"]: q for q in map(json.loads, path.open(encoding="utf-8"))}


def load_qrels(split: str, min_grade: int = 0, root: Path = ROOT) -> dict[str, dict[str, int]]:
    """Judged pairs as {query: {document: grade}}; `min_grade` keeps only pairs at or above it."""
    out: dict[str, dict[str, int]] = {}
    for line in (root / "data/qrels" / f"{split}_v1.qrels").open(encoding="utf-8"):
        q, _, doc, grade = line.split()
        if int(grade) >= min_grade:
            out.setdefault(q, {})[doc] = int(grade)
    return out


def scored_qrels(split: str, relevant_from: int = 2, root: Path = ROOT) -> dict[str, dict[str, int]]:
    """All judged pairs of the queries that have a relevant document (grade `relevant_from` or more), as the study
    scores them (src.benchmark.evaluate leaves the other queries out and reports them)."""
    return {q: d for q, d in load_qrels(split, root=root).items() if max(d.values()) >= relevant_from}


def load_run(name: str, root: Path = ROOT) -> dict[str, dict[str, float]]:
    """A TREC run file from results/retrieval/runs/ as {query: {document: score}}."""
    out: dict[str, dict[str, float]] = {}
    for line in (root / "results/retrieval/runs" / f"{name}.trec").open(encoding="utf-8"):
        q, _, doc, _, score, _ = line.split()
        out.setdefault(q, {})[doc] = float(score)
    return out


def available_runs(split: str, root: Path = ROOT) -> list[str]:
    """Names of the committed runs on a split, for load_run."""
    return sorted(p.stem for p in (root / "results/retrieval/runs").glob(f"*_{split}_v1.trec"))
