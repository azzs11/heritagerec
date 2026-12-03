"""Tests for the cross-language reach analysis (src/benchmark/reach.py, analysis plan S2)."""

from src.benchmark.reach import cross_language_relevant, shares, top


def test_only_relevant_documents_in_another_language_count(tmp_path):
    qrels = tmp_path / "q.qrels"
    qrels.write_text("q1 0 dEn 3\nq1 0 dKn 2\nq1 0 dKn2 1\nq2 0 dHi 2\n")
    rel = cross_language_relevant(
        qrels, {"q1": "en", "q2": "hi"}, {"dEn": "en", "dKn": "kn", "dKn2": "kn", "dHi": "hi"}
    )
    assert rel == {"q1": {"dKn"}}  # dKn2 is only loosely related; q2's document shares its language


def test_shares_read_the_top_of_each_run(tmp_path):
    run = tmp_path / "r.trec"
    run.write_text("q1 Q0 a 1 3 r\nq1 Q0 dKn 2 2 r\nq1 Q0 b 3 1 r\n")
    assert shares({"q1": {"dKn", "x"}}, top(run)) == {"q1": 0.5}
    assert shares({"q1": {"dKn"}}, top(run, depth=1)) == {"q1": 0.0}
