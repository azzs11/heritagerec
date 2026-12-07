"""Tests for src.graph.provenance and provenance_summary: completeness, PROV-O validity, the five-line limit."""

import gzip
import json

from rdflib import Graph

from src.graph import provenance as pv
from src.graph import provenance_summary as ps


def claim(sid, target, rank="normal"):
    return {"id": sid, "rank": rank, "mainsnak": {"snaktype": "value", "datatype": "wikibase-item",
                                                   "datavalue": {"value": {"id": target}}}}  # fmt: skip


ENTITIES = {"Q1": {"claims": {"P131": [claim("Q1$a", "Q2"), claim("Q1$old", "Q3", "deprecated")]}, "revision": 7,
                   "modified": "2026-11-01", "file": "entities_000.json.gz", "retrieved": "2026-11-21T10:00:00+00:00"}}  # fmt: skip
RECORDS = {
    "doc1": {"source": "met", "licence": "CC0", "fetched_at": "2026-11-19", "raw_ref": "x", "url": "u", "sha256": "h"}
}
EDGES = [["doc1", "about", "Q1", "core", "corpus", ""], ["Q1", "P131", "Q2", "core", "wikidata", "7"],
         ["Q1", "in_period", "century:12", "core", "derived", "7"], ["doc1", "in_period", "century:12", "core", "derived", ""]]  # fmt: skip
REPAIRS = {
    ("Q1", "Q2"): {"action": "drop", "constraint": "C5", "date": "2026-12-02", "reason": "wrong", "sheet_row": "r1"}
}


def rows():
    return [pv.edge_provenance(e, ENTITIES, RECORDS, REPAIRS) for e in EDGES]


def test_every_edge_gets_its_source():
    r = {(p["source"], p["relation"]): p for p in rows()}
    assert r[("Q1", "P131")]["statements"] == ["Q1$a"]  # the deprecated statement is not a truthy value
    assert r[("Q1", "P131")]["repair"]["action"] == "drop" and r[("Q1", "P131")]["file"] == "entities_000.json.gz"
    assert r[("doc1", "about")]["record"]["source"] == "met"
    assert r[("doc1", "in_period")]["derived_from"]["record"] == "doc1"
    assert "statements" in r[("Q1", "in_period")]["derived_from"]


def test_jsonld_parses_and_every_edge_has_exactly_one_generation():
    doc = pv.jsonld(rows(), {"commit": "abc1234", "date": "2026-11-21"}, "2026-12-02T00:00:00Z")
    g = Graph().parse(data=json.dumps(doc), format="json-ld")
    result = pv.check(g)
    assert result["edges"] == len(EDGES) and result["edges_without_exactly_one_generation"] == 0
    assert result["invalidated"] == 1  # the dropped edge


def test_gzip_time_reads_the_header(tmp_path):
    path = tmp_path / "x.json.gz"
    with gzip.GzipFile(path, "wb", mtime=1_700_000_000) as f:
        f.write(b"{}")
    assert pv.gzip_time(path).startswith("2023-11-14")


def test_summary_accounts_for_every_edge_within_five_lines():
    sheet = [{"id": "r1", "constraint": "C5", "entities": "Q1 Q2", "decision": "drop", "reason": "wrong"}]
    ix = ps.Index(
        rows(),
        ENTITIES,
        [{"constraint": "C5", "entities": ["Q1", "Q2"]}],
        sheet,
        {"date": "2026-11-21", "commit": "abc"},
    )
    s = ps.summarise(ix, "Q1")
    assert len(s["lines"]) <= ps.MAX_LINES and s["counts"]["other"] == 0
    ev = ps.evaluate(ix, [s])
    assert ev["complete"] == 1 and ev["rows"][0]["edges"] == 3
    assert "C5 x1" in s["lines"][2] and "1 of its edges dropped" in s["lines"][3]
