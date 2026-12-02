"""Query subsets the analysis plan tests on, written as runner TSVs so src.benchmark.evaluate can score them.

    repair        S9: queries whose linked seeds differ between the raw and the repaired gazetteer and graph. Fixed
                  by the repairs and the seed files alone, before any judgement is read.
    entity        S3: queries whose curation target entity is in the graph (the entity oracle has seeds for them).
    cross_script  S5: queries with at least one relevant document (grade 2+) in another language, and so another
                  script, than the query. Read from the qrels.

Usage:
    uv run python -m src.benchmark.subsets repair --split test
    uv run python -m src.benchmark.subsets cross_script --split test
Output:
    data/queries/<split>_v1_<subset>.tsv, and a count on stdout
"""

import argparse
import csv
import gzip
import json

from src.benchmark.reach import RECORDS, cross_language_relevant
from src.corpus.wikimedia import ROOT

QUERIES = ROOT / "data/queries"


def read_seeds(path) -> dict[str, str]:
    return {r[0]: (r[1] if len(r) > 1 else "") for r in csv.reader(path.open(encoding="utf-8"), delimiter="\t")}


def repair(split: str) -> set[str]:
    raw = read_seeds(QUERIES / f"{split}_v1_rp_raw_seeds.tsv")
    repaired = read_seeds(QUERIES / f"{split}_v1_rp_seeds.tsv")
    return {q for q in repaired if raw.get(q, "") != repaired[q]}


def entity(split: str) -> set[str]:
    return {q for q, cell in read_seeds(QUERIES / f"{split}_v1_oracle_entity_seeds.tsv").items() if cell.strip()}


def cross_script(split: str) -> set[str]:
    qrels = ROOT / f"data/qrels/{split}_v1.qrels"
    query_lang = {
        (q := json.loads(line))["qid"]: q["language"] for line in (QUERIES / f"{split}_v1.jsonl").open(encoding="utf-8")
    }
    wanted = {line.split()[2] for line in qrels.open(encoding="utf-8")}
    doc_lang = {}
    for line in gzip.open(RECORDS, "rt", encoding="utf-8"):
        r = json.loads(line)
        if r["id"] in wanted:
            doc_lang[r["id"]] = r["language"]
    return set(cross_language_relevant(qrels, query_lang, doc_lang))


def write(split: str, name: str, qids: set[str]) -> None:
    rows = [r for r in csv.reader((QUERIES / f"{split}_v1.tsv").open(encoding="utf-8"), delimiter="\t") if r[0] in qids]
    out = QUERIES / f"{split}_v1_{name}.tsv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)
    print(f"{out}: {len(rows)} queries")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("subset", choices=["repair", "entity", "cross_script"])
    p.add_argument("--split", default="test")
    a = p.parse_args()
    write(a.split, a.subset, {"repair": repair, "entity": entity, "cross_script": cross_script}[a.subset](a.split))


if __name__ == "__main__":
    main()
