"""Where every core-graph edge came from and what has happened to it (decision 0049).

The edge list (`data/graph/core_v1/edges.tsv.gz`) is not rewritten: the frozen runs read it and its checksum is
recorded with them. Each edge's provenance is a sidecar record, rebuilt from the same saved responses the build used:

    wikidata edges   the statement id(s) that state the fact, the item's revision at retrieval, the saved response
                     file and its retrieval time (the time gzip wrote into the file's header when it was saved)
    about edges      the corpus record, its source, licence, retrieval time and raw reference
    in_period edges  derived: from a record's dates, or from an entity's date statements (P571, P580, P582, P576)
    repairs          for edges the author's budget sheet acted on (decision 0043): the action, the constraint that
                     flagged it, the decision date (the sheet's date in decision 0043's addendum) and the reason

`jsonld` writes the same as W3C PROV-O in JSON-LD: entities (statements, saved responses, records, edges),
activities (retrieval, the graph build, the constraint check, the author's review) and agents (the build script at
its commit, the author as reviewer). Every edge has exactly one generating activity, the build; an edge the author
dropped is also invalidated by the review. `validate` parses the JSON-LD with rdflib and checks that.

Usage:
    uv run python -m src.graph.provenance build | jsonld | validate
Outputs:
    data/graph/core_v1/provenance.jsonl.gz; results/graph/provenance_v1.jsonld.gz (gzip: about 20 MB as plain
    text); results/graph/provenance_v1.json (counts and the validation result)
"""

import argparse
import csv
import gzip
import json
import struct
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from src.corpus.wikimedia import ROOT
from src.graph.core_graph import DATE_PROPS, RAW_DIR, truthy

EDGES = ROOT / "data/graph/core_v1/edges.tsv.gz"
RECORDS = ROOT / "data/corpus_v1/records.jsonl.gz"
SHEET = ROOT / "data/graph/repair_sheet_v1.csv"
CONSTRAINTS = ROOT / "results/graph/constraints_v1.json"
BUILD = ROOT / "results/graph/core_v1.json"
OUT = ROOT / "data/graph/core_v1/provenance.jsonl.gz"
JSONLD = ROOT / "results/graph/provenance_v1.jsonld.gz"
REPORT = ROOT / "results/graph/provenance_v1.json"
REVIEW_DATE = "2026-12-02"  # the budget sheet's decisions, decision 0043 addendum
PROV = "http://www.w3.org/ns/prov#"


def gzip_time(path: Path) -> str:
    """The modification time gzip stored in the file's header: when the response was saved."""
    with open(path, "rb") as f:
        head = f.read(8)
    seconds = struct.unpack("<I", head[4:8])[0]
    return datetime.fromtimestamp(seconds, UTC).isoformat(timespec="seconds") if seconds else ""


def saved_entities(raw_dir: Path = RAW_DIR) -> dict[str, dict]:
    """Entity id -> claims, revision, modified date, and the saved response that held it. When an entity is in
    more than one file, the one with the highest revision is kept: the build used the latest request for it."""
    out: dict[str, dict] = {}
    for path in sorted(raw_dir.glob("*.json.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            entities = json.load(f).get("entities", {})
        when = gzip_time(path)
        for qid, e in entities.items():
            if "missing" in e:
                continue
            rev, key = int(e.get("lastrevid", 0)), e.get("id", qid)
            if key not in out or rev > out[key]["revision"]:
                out[key] = {"claims": e.get("claims", {}), "revision": rev, "modified": e.get("modified", ""),
                                         "file": path.name, "retrieved": when}  # fmt: skip
    return out


def statement_ids(claims: dict, prop: str, target: str) -> list[str]:
    ids = []
    for s in truthy(claims.get(prop, [])):
        snak = s.get("mainsnak", {})
        if snak.get("snaktype") == "value" and snak.get("datavalue", {}).get("value", {}).get("id") == target:
            ids.append(s["id"])
    return ids


def date_statement_ids(claims: dict) -> list[str]:
    return [
        s["id"]
        for p in DATE_PROPS
        for s in truthy(claims.get(p, []))
        if s.get("mainsnak", {}).get("snaktype") == "value"
    ]


def read_records() -> dict[str, dict]:
    keep = ("source", "licence", "fetched_at", "raw_ref", "url", "sha256")
    return {r["id"]: {k: r.get(k) for k in keep} for r in map(json.loads, gzip.open(RECORDS, "rt", encoding="utf-8"))}


def sheet_repairs() -> dict[tuple[str, str], dict]:
    """Edges the budget sheet acted on. Only C5 rows name an edge ("located in"); C3 rows are about names."""
    out = {}
    for r in csv.DictReader(SHEET.open(encoding="utf-8")):
        if r["constraint"] != "C5":
            continue
        a, b = r["entities"].split()[:2]
        out[(a, b)] = {"action": r["decision"].strip().lower(), "constraint": "C5", "date": REVIEW_DATE,
                       "reason": r["reason"].strip(), "sheet_row": r["id"]}  # fmt: skip
    return out


def edge_provenance(edge: list[str], entities: dict, records: dict, repairs: dict) -> dict:
    s, r, t, layer, origin, revision = edge
    p = {"source": s, "relation": r, "target": t, "origin": origin}
    if origin == "wikidata":
        e = entities.get(s, {})
        p.update(statements=statement_ids(e.get("claims", {}), r, t), revision=revision, file=e.get("file", ""),
                 retrieved=e.get("retrieved", ""))  # fmt: skip
        if r == "P131" and (s, t) in repairs:
            p["repair"] = repairs[(s, t)]
    elif origin == "corpus":
        p["record"] = records.get(s, {})
    elif s in records:  # derived from a record's dates
        p["derived_from"] = {"record": s, **records[s]}
    else:  # derived from an entity's date statements
        e = entities.get(s, {})
        p["derived_from"] = {"statements": date_statement_ids(e.get("claims", {})), "revision": revision,
                             "file": e.get("file", ""), "retrieved": e.get("retrieved", "")}  # fmt: skip
    return p


def read_edges() -> list[list[str]]:
    with gzip.open(EDGES, "rt", encoding="utf-8") as f:
        next(f)
        return [line.rstrip("\n").split("\t") for line in f if line.strip()]


def build() -> None:
    entities, records, repairs = saved_entities(), read_records(), sheet_repairs()
    rows = [edge_provenance(e, entities, records, repairs) for e in read_edges()]
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for p in rows:
            f.write(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n")
    missing = sum(1 for p in rows if p["origin"] == "wikidata" and not p["statements"])
    print(f"wrote {OUT}: {len(rows)} edges; wikidata edges without a matching statement: {missing}")


def read_provenance(path: Path = OUT) -> list[dict]:
    return [json.loads(line) for line in gzip.open(path, "rt", encoding="utf-8")]


def iri(text: str) -> str:
    return quote(text, safe=":")


def edge_id(p: dict) -> str:
    return f"edge:{iri(p['source'])}/{iri(p['relation'])}/{iri(p['target'])}"


def jsonld(rows: list[dict], build_info: dict, check_time: str) -> dict:
    """PROV-O as JSON-LD. Ids are compact IRIs under the prefixes in the context."""
    commit = build_info.get("commit", "")
    graph: list[dict] = [
        {"@id": f"agent:core_graph@{commit[:7]}", "@type": ["prov:SoftwareAgent"], "rdfs:label": f"src/graph/core_graph.py at commit {commit}"},
        {"@id": "agent:reviewer", "@type": ["prov:Person"], "rdfs:label": "the author, reviewing the repair budget sheet"},
        {"@id": "activity:build", "@type": "prov:Activity", "prov:endedAtTime": build_info.get("date", ""),
         "prov:wasAssociatedWith": {"@id": f"agent:core_graph@{commit[:7]}"}},
        {"@id": "activity:constraint_check", "@type": "prov:Activity", "prov:endedAtTime": check_time,
         "prov:used": {"@id": "graph:core_v1"}},
        {"@id": "activity:review", "@type": "prov:Activity", "prov:endedAtTime": REVIEW_DATE,
         "prov:wasAssociatedWith": {"@id": "agent:reviewer"}, "prov:wasInformedBy": {"@id": "activity:constraint_check"}},
        {"@id": "graph:core_v1", "@type": "prov:Entity", "prov:wasGeneratedBy": {"@id": "activity:build"}},
    ]  # fmt: skip
    files, statements, recs = {}, set(), set()
    for p in rows:
        e = {"@id": edge_id(p), "@type": "prov:Entity", "hr:relation": p["relation"], "hr:origin": p["origin"],
             "prov:wasGeneratedBy": {"@id": "activity:build"}}  # fmt: skip
        sources = []
        src = p if p["origin"] == "wikidata" else p.get("derived_from", {})
        for st in src.get("statements", []):
            sources.append({"@id": f"wds:{st}"})
            statements.add(st)
        if src.get("file"):
            files[src["file"]] = src.get("retrieved", "")
            e["prov:hadPrimarySource"] = {"@id": f"file:{iri(src['file'])}"}
        record = p["source"] if p["origin"] == "corpus" else src.get("record")
        if record:
            sources.append({"@id": f"record:{iri(record)}"})
            recs.add(record)
        if sources:
            e["prov:wasDerivedFrom"] = sources
        if "repair" in p:
            rep = p["repair"]
            e.update({"hr:repairAction": rep["action"], "hr:flaggedBy": rep["constraint"], "hr:reason": rep["reason"]})
            if rep["action"] == "drop":
                e["prov:wasInvalidatedBy"] = {"@id": "activity:review"}
        graph.append(e)
    for name, when in sorted(files.items()):
        graph.append({"@id": f"activity:retrieve/{name}", "@type": "prov:Activity", "prov:startedAtTime": when})
        graph.append(
            {"@id": f"file:{name}", "@type": "prov:Entity", "prov:wasGeneratedBy": {"@id": f"activity:retrieve/{name}"}}
        )
    graph += [{"@id": f"wds:{s}", "@type": "prov:Entity"} for s in sorted(statements)]
    graph += [{"@id": f"record:{iri(r)}", "@type": "prov:Entity"} for r in sorted(recs)]
    context = {"prov": PROV, "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
               "hr": "https://github.com/azzs11/heritagerec/vocab#", "wds": "http://www.wikidata.org/entity/statement/",
               "edge": "https://github.com/azzs11/heritagerec/graph/core_v1/edge/",
               "record": "https://github.com/azzs11/heritagerec/corpus_v1/record/",
               "file": "https://github.com/azzs11/heritagerec/raw/graph_core_v1/",
               "activity": "https://github.com/azzs11/heritagerec/activity/",
               "agent": "https://github.com/azzs11/heritagerec/agent/",
               "graph": "https://github.com/azzs11/heritagerec/graph/"}  # fmt: skip
    return {"@context": context, "@graph": graph}


def write_jsonld() -> None:
    build_info = json.loads(BUILD.read_text())
    check_time = json.loads(CONSTRAINTS.read_text()).get("generated", "")
    doc = jsonld(read_provenance(), build_info, check_time)
    with gzip.open(JSONLD, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    print(f"wrote {JSONLD} ({len(doc['@graph'])} nodes)")


def check(graph) -> dict:
    """Every edge entity has exactly one prov:wasGeneratedBy; counts by type."""
    from rdflib import RDF, Namespace

    prov = Namespace(PROV)
    edge_prefix = "https://github.com/azzs11/heritagerec/graph/core_v1/edge/"
    edges = {s for s in graph.subjects(RDF.type, prov.Entity) if str(s).startswith(edge_prefix)}
    generated = Counter(s for s, _, _ in graph.triples((None, prov.wasGeneratedBy, None)) if s in edges)
    bad = [str(e) for e in edges if generated[e] != 1]
    return {"triples": len(graph), "edges": len(edges), "edges_without_exactly_one_generation": len(bad),
            "examples": bad[:5], "invalidated": len(set(graph.subjects(prov.wasInvalidatedBy, None)))}  # fmt: skip


def validate() -> None:
    from rdflib import Graph

    g = Graph()
    with gzip.open(JSONLD, "rt", encoding="utf-8") as f:
        g.parse(data=f.read(), format="json-ld")
    result = check(g)
    rows = read_provenance()
    result["sidecar_edges"] = len(rows)
    result["wikidata_edges_without_statement"] = sum(
        1 for p in rows if p["origin"] == "wikidata" and not p["statements"]
    )
    result["by_origin"] = dict(Counter(p["origin"] for p in rows))
    result["repaired_edges"] = dict(Counter(p["repair"]["action"] for p in rows if "repair" in p))
    matched = {(p["source"], p["target"]) for p in rows if "repair" in p}
    result["sheet_rows_without_core_edge"] = sorted(
        v["sheet_row"] for k, v in sheet_repairs().items() if k not in matched
    )
    result["valid"] = result["edges"] == len(rows) and result["edges_without_exactly_one_generation"] == 0
    result["generated"] = datetime.now(UTC).isoformat(timespec="seconds")
    REPORT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    if not result["valid"]:
        raise SystemExit("provenance is not valid")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("build", "jsonld", "validate"))
    a = p.parse_args()
    {"build": build, "jsonld": write_jsonld, "validate": validate}[a.step]()


if __name__ == "__main__":
    main()
