"""Tests for the Neo4j export (src/graph/neo4j_export.py, decision 0029 option C).

The export must hold exactly the graph the study computes on: the same nodes, and every core and proximity edge with
its relation, so a Cypher query over it answers about the same graph. The data test runs where the graph files and
the export exist and is skipped elsewhere (CI has no graph build).
"""

import csv
import gzip
import io
import json
from collections import Counter

import pytest

from src.graph import neo4j_export as nx

HAVE_DATA = all(
    p.exists()
    for p in (
        nx.CORE / "nodes.jsonl.gz",
        nx.CORE / "edges.tsv.gz",
        nx.PROXIMITY,
        nx.OUT / "nodes.csv.gz",
        nx.OUT / "relationships_core.csv.gz",
        nx.OUT / "relationships_proximity.csv.gz",
    )
)


def read_csv_gz(path) -> tuple[list[str], list[list[str]]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def test_relation_types_read_as_cypher_names():
    assert nx.rel_type("P131") == "LOCATED_IN_THE_ADMINISTRATIVE_ENTITY"
    assert nx.rel_type("about") == "ABOUT"
    assert nx.rel_type("in_period") == "IN_CENTURY"
    assert nx.rel_type("near") == "NEAR"


def test_rows_keep_every_field_and_labels_follow_the_kind():
    nodes = [
        {"id": "Q1", "kind": "entity", "type": "site", "labels": {"en": "A  temple", "kn": "ದೇವಾಲಯ"}, "classes": ["Q44539"]},
        {"id": "wikipedia:en:1", "kind": "document", "labels": {"en": "A page"}},
    ]  # fmt: skip
    rows = list(nx.node_rows(nodes))
    assert rows[0][0] == "Q1" and rows[0][3] == "A temple" and rows[0][5] == "ದೇವಾಲಯ"
    assert rows[0][-1] == "Entity;Site" and rows[1][-1] == "Document"
    core = list(nx.core_rows([["Q1", "P131", "Q2", "core", "wikidata", "123"]]))
    assert core == [["Q1", "Q2", "LOCATED_IN_THE_ADMINISTRATIVE_ENTITY", "P131", "core", "wikidata", "123"]]
    prov = {("Q1", "P131", "Q2"): {"origin": "wikidata", "statements": ["Q1$a", "Q1$b"], "retrieved": "2026-11-21",
                                   "file": "entities_000.json.gz", "repair": {"action": "drop", "reason": "wrong"}}}  # fmt: skip
    with_prov = list(nx.core_rows([["Q1", "P131", "Q2", "core", "wikidata", "123"]], prov))[0]
    assert with_prov[7:] == ["Q1$a;Q1$b", "2026-11-21", "entities_000.json.gz", "", "drop", "wrong"]


def test_written_files_are_byte_identical_on_a_rerun(tmp_path):
    a, b = tmp_path / "a.csv.gz", tmp_path / "b.csv.gz"
    for path in (a, b):
        assert nx.write_csv(path, ["id:ID", "label_en"], [["Q1", "Belur, Hassan"], ["Q2", 'say "hi"']]) == 2
    assert a.read_bytes() == b.read_bytes()  # mtime 0: the checksums in the report stay stable
    header, rows = read_csv_gz(a)
    assert header == ["id:ID", "label_en"] and rows[0] == ["Q1", "Belur, Hassan"] and rows[1] == ["Q2", 'say "hi"']


@pytest.mark.skipif(not HAVE_DATA, reason="needs the built graph and its Neo4j export")
def test_export_holds_exactly_the_graph_the_study_uses():
    graph_nodes = {json.loads(line)["id"] for line in gzip.open(nx.CORE / "nodes.jsonl.gz", "rt", encoding="utf-8")}
    _, node_rows = read_csv_gz(nx.OUT / "nodes.csv.gz")
    exported = [r[0] for r in node_rows]
    assert len(exported) == len(set(exported)), "a node is exported twice"
    assert set(exported) == graph_nodes

    for edges, export in (
        (nx.CORE / "edges.tsv.gz", "relationships_core.csv.gz"),
        (nx.PROXIMITY, "relationships_proximity.csv.gz"),
    ):
        want = Counter((r[0], r[2], r[1]) for r in nx.read_tsv(edges))  # source, target, relation
        _, rows = read_csv_gz(nx.OUT / export)
        got = Counter((r[0], r[1], r[3]) for r in rows)  # :START_ID, :END_ID, property
        assert got == want, f"{export} differs from {edges.name}"
        assert all(r[0] in graph_nodes and r[1] in graph_nodes for r in rows), f"{export} has a dangling end"


def test_import_script_names_every_exported_file():
    script = nx.OUT / "import.sh"
    if not script.exists():
        pytest.skip("the export has not been built here")
    text = io.open(script, encoding="utf-8").read()
    for name in ("nodes.csv.gz", "relationships_core.csv.gz", "relationships_proximity.csv.gz"):
        assert name in text
