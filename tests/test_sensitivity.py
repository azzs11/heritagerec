"""Tests for src.benchmark.sensitivity: relevance levels, recall thresholds and the runs the six tests compare."""

from ir_measures import Qrel

from src.benchmark import sensitivity
from src.benchmark.primary import NDCG, RECALL


def write_run(path, rows):
    path.write_text("".join(f"{q} Q0 {d} {i + 1} {s} t\n" for i, (q, d, s) in enumerate(rows)))
    return path


def test_the_stricter_level_gives_no_gain_below_grade_three():
    qrels = [Qrel("q1", "a", 3), Qrel("q1", "b", 2), Qrel("q1", "c", 1)]
    assert [q.relevance for q in sensitivity.at_level(qrels, 3, True)] == [3, 0, 0]
    assert sensitivity.at_level(qrels, 1, False) == qrels


def test_recall_counts_documents_from_the_level_on(tmp_path):
    qrels = [Qrel("q1", "a", 3), Qrel("q1", "b", 1)]
    run = write_run(tmp_path / "r.trec", [("q1", "b", 2.0)])
    assert sensitivity.per_query(qrels, run, ["q1"], 1)[RECALL]["q1"] == 0.5
    assert sensitivity.per_query(qrels, run, ["q1"], 3)[RECALL]["q1"] == 0.0


def test_a_query_the_run_skips_scores_zero(tmp_path):
    qrels = [Qrel("q1", "a", 2), Qrel("q2", "a", 2)]
    run = write_run(tmp_path / "r.trec", [("q1", "a", 1.0)])
    values = sensitivity.per_query(qrels, run, ["q1", "q2"], 2)
    assert values[NDCG] == {"q1": 1.0, "q2": 0.0}


def test_the_family_runs_cover_every_system_the_six_tests_compare():
    names = set(sensitivity.family_runs("test"))
    assert "bge_m3_all_translate_test_v1" in names
    assert {"ppr_rp_hub0_test_v1", "bm25_test_v1", "rrf_text_test_v1", "rrf_ent_test_v1"} <= names
    assert len(names) == 8
