"""Tests for the graph runs' seed file (src/graph_retrieval/query_seeds.py, decisions 0026, 0027)."""

import json
import sys

from src.graph_retrieval import query_seeds
from src.graph_retrieval.ppr import parse_seeds


def test_seed_cell_is_sorted_and_readable_by_the_ppr_runner():
    cell = query_seeds.seeds_cell({"Q2": 0.5, "Q1": 1.0})
    assert cell == "Q1:1.000000;Q2:0.500000"
    assert parse_seeds(cell) == {"Q1": 1.0, "Q2": 0.5}
    assert query_seeds.seeds_cell({}) == ""


def test_seeds_file_has_one_line_per_query_and_empty_seeds_when_nothing_links(tmp_path, monkeypatch):
    monkeypatch.setattr(query_seeds, "REPORTS", tmp_path)
    monkeypatch.setattr(query_seeds, "ROOT", tmp_path)
    queries = tmp_path / "dev_v1.tsv"
    queries.write_text("q1\ten\tHoysala temples at Belur\nq2\ten\thow were these made\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["query_seeds", "--queries", str(queries)])
    query_seeds.main()
    lines = (tmp_path / "dev_v1_seeds.tsv").read_text(encoding="utf-8").splitlines()
    assert [line.split("\t")[0] for line in lines] == ["q1", "q2"]
    assert parse_seeds(lines[0].split("\t")[1])  # Hoysala and Belur link
    assert lines[1] == "q2\t"  # nothing links: the graph run returns nothing, scored zero
    report = json.loads((tmp_path / "seeds_dev_v1.json").read_text())
    assert report["queries"] == 2 and report["with_seeds"] == 1


def test_facet_oracle_parts(tmp_path, monkeypatch):
    from src.graph_retrieval import oracle_seeds, region_period

    q = tmp_path / "queries"
    q.mkdir()
    (q / "dev_v1.jsonl").write_text('{"qid": "q1"}\n{"qid": "q2"}\n', encoding="utf-8")
    (q / "dev_facets_v1.csv").write_text(
        "qid,language,query,region,period,subject,entity,notes\n"
        "q1,en,a,none,none,x,Khajuraho; Not Here,\nq2,en,b,west India,600 to 1200 CE,y,,\n", encoding="utf-8"
    )  # fmt: skip
    (q / "dev_facets_entities_v1.csv").write_text(
        "name,qid,graph_label,match\nKhajuraho,Q178948,Khajuraho,exact label\nNot Here,,,not in graph\n",
        encoding="utf-8",
    )
    nodes = tmp_path / "nodes.jsonl.gz"
    import gzip
    import json

    with gzip.open(nodes, "wt", encoding="utf-8") as f:
        for n in ("Q178948", "Q1191", "century:7", "century:12"):
            f.write(json.dumps({"id": n}) + "\n")
    monkeypatch.setattr(oracle_seeds, "QUERIES", q)
    monkeypatch.setattr(oracle_seeds, "FACETS", q / "dev_facets_v1.csv")
    monkeypatch.setattr(oracle_seeds, "FACET_ENTITIES", q / "dev_facets_entities_v1.csv")
    monkeypatch.setattr(oracle_seeds, "NODES", nodes)
    monkeypatch.setattr(
        region_period, "fetch_regions", lambda: {"Q1151567": {"members": ["Q1191"], "forms": ["west india"]}}
    )
    out = oracle_seeds.facet_oracle("dev")
    assert out["all"]["q1"] == {"Q178948": 1.0} == out["ent"]["q1"]
    assert out["rp"]["q1"] == {}
    assert out["ent"]["q2"] == {}
    assert "Q1191" in out["rp"]["q2"] and "century:7" in out["rp"]["q2"] and "century:12" in out["rp"]["q2"]
