"""Seeds for the graph runs: each query's linked entities, as the PageRank runner reads them (decisions 0026, 0027).

Reads a query TSV (query id, language, text; the file the BM25 and dense runners read), links every query with the
gazetteer linker, and writes the seeds TSV `src.graph_retrieval.ppr --queries` takes: query id, then
`Q1:weight;Q2:weight`. A query with no linked entity gets an empty seed list, so the graph run returns nothing for
it and the evaluation scores it zero (src.benchmark.evaluate counts it, it is not dropped). The report gives the
linked share overall and per language, and how the mentions were matched.

With --regions (decision 0039), the grid's regions add their member states, India is never a seed, and with
--periods too the named periods add the graph's century nodes (`region_period.py`); the files then carry `_r` or
`_rp` in their names, beside the plain ones.

Usage:
    uv run python -m src.graph_retrieval.query_seeds --queries data/queries/dev_v1.tsv [--regions [--periods]]
Outputs:
    data/queries/<stem>_seeds.tsv (or <stem>_r_seeds.tsv, <stem>_rp_seeds.tsv)
    results/retrieval/seeds_<stem>.json (or seeds_<stem>_r.json, seeds_<stem>_rp.json)
"""

import argparse
import csv
import gzip
import json
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from src.corpus.wikimedia import ROOT
from src.graph_retrieval import region_period
from src.graph_retrieval.linker import link, load

REPORTS = ROOT / "results/retrieval"
NODES = ROOT / "data/graph/core_v1/nodes.jsonl.gz"


def seeds_cell(seeds: dict[str, float]) -> str:
    return ";".join(f"{q}:{w:.6f}" for q, w in sorted(seeds.items()))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--queries", type=Path, required=True)
    p.add_argument("--regions", action="store_true", help="add region seeds and never seed India (decision 0039)")
    p.add_argument("--periods", action="store_true", help="with --regions: add century seeds too")
    p.add_argument("--types", action="store_true", help="with --periods: add type-layer class seeds (0042)")
    p.add_argument("--raw-graph", action="store_true", help="link with the unrepaired gazetteer (decision 0043)")
    a = p.parse_args()
    if a.periods and not a.regions:
        raise SystemExit("--periods goes with --regions")
    rows = list(csv.reader(open(a.queries, encoding="utf-8"), delimiter="\t"))
    gaz = load(repairs=not a.raw_graph)
    if a.types and not a.periods:
        raise SystemExit("--types goes with --regions --periods")
    tag = "_rpt" if a.types else ("_rp" if a.periods else ("_r" if a.regions else ""))
    tag += "_raw" if a.raw_graph else ""
    type_index = region_period.load_types() if a.types else None
    if a.regions:
        regions = region_period.fetch_regions()
        nodes = {json.loads(line)["id"] for line in gzip.open(NODES, "rt", encoding="utf-8")}
        if a.types:
            nodes |= {json.loads(line)["id"] for line in gzip.open(region_period.TYPE_LAYER / "nodes.jsonl.gz", "rt")}
    # Resolved, so the report can name the file relative to the repository when the path was given relative.
    out = a.queries.resolve().with_name(f"{a.queries.stem}{tag}_seeds.tsv")
    linked, methods, by_lang = 0, Counter(), Counter()
    kinds = Counter()
    total_lang = Counter(lang for _, lang, _ in rows)
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        for qid, lang, text in rows:
            result = link(text, gaz)
            if a.regions:
                found = region_period.find_regions(text, regions)
                result["seeds"] = region_period.seeds(result["seeds"], text, regions, nodes, a.periods, type_index)
                kinds["region named"] += bool(found)
                kinds["century seeds"] += any(q.startswith("century:") for q in result["seeds"])
            writer.writerow([qid, seeds_cell(result["seeds"])])
            if result["seeds"]:
                linked += 1
                by_lang[lang] += 1
            methods.update(m["method"] for m in result["mentions"])
    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip(),
        "queries": len(rows),
        "with_seeds": linked,
        "with_seeds_by_language": {lang: f"{by_lang[lang]} of {n}" for lang, n in sorted(total_lang.items())},
        "mentions_by_method": dict(methods),
        "regions_and_periods": dict(kinds) if a.regions else None,
        "seeds_file": str(out.relative_to(ROOT)),
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"seeds_{a.queries.stem}{tag}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{out.relative_to(ROOT)}: {linked} of {len(rows)} queries have seeds")


if __name__ == "__main__":
    main()
