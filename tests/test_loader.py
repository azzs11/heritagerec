"""Tests for src.benchmark.loader: queries, graded labels and runs as the dictionaries ranx accepts."""

import json

from src.benchmark import loader


def make(tmp_path):
    (tmp_path / "data/queries").mkdir(parents=True)
    (tmp_path / "data/qrels").mkdir(parents=True)
    (tmp_path / "results/retrieval/runs").mkdir(parents=True)
    (tmp_path / "data/queries/test_v1.jsonl").write_text(
        json.dumps({"qid": "q1", "text": "Hampi", "language": "en"}) + "\n"
    )
    (tmp_path / "data/qrels/test_v1.qrels").write_text("q1 0 d1 3\nq1 0 d2 1\nq2 0 d3 0\n")
    (tmp_path / "results/retrieval/runs/bm25_test_v1.trec").write_text("q1 Q0 d1 1 9.5 bm25\nq1 Q0 d2 2 4.0 bm25\n")
    return tmp_path


def test_qrels_keep_their_grades_and_can_be_cut(tmp_path):
    root = make(tmp_path)
    assert loader.load_qrels("test", root=root) == {"q1": {"d1": 3, "d2": 1}, "q2": {"d3": 0}}
    assert loader.load_qrels("test", min_grade=2, root=root) == {"q1": {"d1": 3}}
    # q2 has nothing graded 2 or more, so the study does not score it.
    assert loader.scored_qrels("test", root=root) == {"q1": {"d1": 3, "d2": 1}}


def test_runs_and_queries_load_by_name(tmp_path):
    root = make(tmp_path)
    assert loader.load_run("bm25_test_v1", root=root) == {"q1": {"d1": 9.5, "d2": 4.0}}
    assert loader.load_queries("test", root=root)["q1"]["text"] == "Hampi"
    assert loader.available_runs("test", root=root) == ["bm25_test_v1"]


def test_the_committed_test_split_loads_whole():
    qrels = loader.load_qrels("test")
    assert len(loader.load_queries("test")) == 190
    assert len(loader.scored_qrels("test")) == 158  # as results/benchmark/test_v1 reports
    assert sum(len(d) for d in qrels.values()) == sum(1 for _ in open(loader.QRELS / "test_v1.qrels"))
