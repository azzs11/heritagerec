"""Oracle seeds: the graph walk started from what each query is known to be about (diagnostic only, decision 0041).

Every benchmark query was written from a grid cell that names its region and period (decision 0021), and the author
marked a target entity for many of them during curation. Seeding PageRank from those, instead of from what the
linker finds in the query text, gives an upper bound for graph retrieval with perfect query linking. The gap between
this run and the linker's run measures how much of graph retrieval's shortfall is linking rather than structure.

This is not a system: it reads benchmark metadata no real searcher supplies, so its runs are reported as a
diagnostic and never compared with the systems as if they were one. Seeds are built with the same rules as the
linker's region and period seeds (`region_period.seeds`), so only the source of the facts differs.

Two sources (W4):
    cell     the curation grid cell's region and period and the curation target entity (the first diagnostic)
    facets   the author's blind marks of region, period and entities for each dev query
             (`data/queries/dev_facets_v1.csv`; entity names matched to graph nodes in
             `data/queries/dev_facets_entities_v1.csv`). Written three ways, so the loss can be split by part:
             all marks, entities only, region and period only.

Usage:
    uv run python -m src.graph_retrieval.oracle_seeds --split dev [--source cell|facets|entity]
    (entity, analysis plan S3, also runs on test: seeds from the curation target entity only)
Output:
    data/queries/<split>_v1_oracle_seeds.tsv                 (cell)
    data/queries/<split>_v1_oracle_facets{,_ent,_rp}_seeds.tsv  (facets)
    data/queries/<split>_v1_oracle_entity_seeds.tsv          (entity)
"""

import argparse
import csv
import gzip
import json

from src.corpus.wikimedia import ROOT
from src.graph_retrieval import region_period
from src.graph_retrieval.query_seeds import NODES, seeds_cell

QUERIES = ROOT / "data/queries"
CURATION = QUERIES / "curation_v1.csv"
FACETS = QUERIES / "dev_facets_v1.csv"
FACET_ENTITIES = QUERIES / "dev_facets_entities_v1.csv"


def oracle(split: str) -> dict[str, dict[str, float]]:
    cells = {r["cell_id"]: r for r in csv.DictReader(CURATION.open(encoding="utf-8-sig"))}
    regions = region_period.fetch_regions()
    by_name = {name.lower(): q for q, name in region_period.REGIONS.items()}
    nodes = {json.loads(line)["id"] for line in gzip.open(NODES, "rt", encoding="utf-8")}
    out = {}
    for line in (QUERIES / f"{split}_v1.jsonl").open(encoding="utf-8"):
        q = json.loads(line)
        cell = cells.get(q["cell_id"], {})
        entity = {q["target_entity"]: 1.0} if q.get("target_entity") else {}
        # The cell's region and period, written as text the region and period rules read.
        region = by_name.get(cell.get("region", "").lower())
        text = " ".join(filter(None, [region_period.REGIONS.get(region, ""), cell.get("period", "")]))
        out[q["qid"]] = region_period.seeds(entity, text, regions, nodes)
    return out


def facet_oracle(split: str) -> dict[str, dict[str, dict[str, float]]]:
    """Seeds from the author's facet marks: {"all": ..., "ent": ..., "rp": ...} by query. "none", "pan-India" and
    undated periods give no seed (India is never a seed); entities not in the graph are skipped and counted."""
    qids = {r["name"]: r["qid"] for r in csv.DictReader(FACET_ENTITIES.open(encoding="utf-8"))}
    regions = region_period.fetch_regions()
    nodes = {json.loads(line)["id"] for line in gzip.open(NODES, "rt", encoding="utf-8")}
    split_ids = {json.loads(line)["qid"] for line in (QUERIES / f"{split}_v1.jsonl").open(encoding="utf-8")}
    out = {"all": {}, "ent": {}, "rp": {}}
    for r in csv.DictReader(FACETS.open(encoding="utf-8-sig")):
        if r["qid"] not in split_ids:
            continue
        names = [n.strip() for n in r["entity"].split(";") if n.strip()]
        missing = [n for n in names if n not in qids]
        if missing:
            raise SystemExit(f"{r['qid']}: {missing} not in {FACET_ENTITIES.name}")
        entity = {qids[n]: 1.0 for n in names if qids[n]}
        text = " ".join(v for v in (r["region"], r["period"]) if v.strip().lower() != "none")
        out["all"][r["qid"]] = region_period.seeds(entity, text, regions, nodes)
        out["ent"][r["qid"]] = region_period.seeds(entity, "", regions, nodes)
        out["rp"][r["qid"]] = region_period.seeds({}, text, regions, nodes)
    if set(out["all"]) != split_ids:
        raise SystemExit(f"{FACETS.name} lacks {sorted(split_ids - set(out['all']))}")
    return out


def entity_oracle(split: str) -> dict[str, dict[str, float]]:
    """Seeds from each query's curation target entity only (analysis plan S3); queries without one get none."""
    nodes = {json.loads(line)["id"] for line in gzip.open(NODES, "rt", encoding="utf-8")}
    out = {}
    for line in (QUERIES / f"{split}_v1.jsonl").open(encoding="utf-8"):
        q = json.loads(line)
        target = q.get("target_entity") or ""
        out[q["qid"]] = {target: 1.0} if target in nodes and target != region_period.INDIA else {}
    return out


def write(seeds: dict[str, dict[str, float]], out) -> None:
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        for qid, s in seeds.items():
            w.writerow([qid, seeds_cell(s)])
    print(f"{out.relative_to(ROOT)}: {sum(bool(s) for s in seeds.values())} of {len(seeds)} queries have seeds")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--split", default="dev")
    p.add_argument("--source", choices=("cell", "facets", "entity"), default="cell")
    a = p.parse_args()
    if a.source == "entity":
        # Analysis plan S3, on dev and test: PageRank from the curation target entity alone.
        write(entity_oracle(a.split), QUERIES / f"{a.split}_v1_oracle_entity_seeds.tsv")
        return
    if a.split != "dev":
        raise SystemExit("cell and facet oracles are dev diagnostics")
    if a.source == "cell":
        write(oracle(a.split), QUERIES / f"{a.split}_v1_oracle_seeds.tsv")
        return
    for part, seeds in facet_oracle(a.split).items():
        suffix = "" if part == "all" else f"_{part}"
        write(seeds, QUERIES / f"{a.split}_v1_oracle_facets{suffix}_seeds.tsv")


if __name__ == "__main__":
    main()
