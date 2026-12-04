"""Tests for src.graph.repair_report: Wilson intervals and which queries the graph repairs reach."""

import pytest

from src.graph import repair_report


def test_precision_interval_is_wilson_and_empty_without_reviews():
    low, high = repair_report.wilson(7, 7)
    assert 0.6 < low < 0.7 and high == pytest.approx(1.0)
    assert repair_report.wilson(0, 0) is None


def test_reach_lists_the_queries_whose_seeds_the_repairs_change(tmp_path, monkeypatch):
    q = tmp_path / "data/queries"
    q.mkdir(parents=True)
    (q / "dev_v1_rp_seeds.tsv").write_text("q1\tQ1:1.0\nq2\tQ2:1.0\n")
    (q / "dev_v1_rp_raw_seeds.tsv").write_text("q1\tQ1:1.0\nq2\tQ2:0.5;Q3:0.5\n")
    b = tmp_path / "results/benchmark/dev_v1"
    b.mkdir(parents=True)
    rows = ["system\tquery_id\tnDCG@10"]
    rows += [f"ppr_rp_hub0_dev_v1\t{x}\t{v}" for x, v in (("q1", 0.5), ("q2", 0.4))]
    rows += [f"ppr_rp_raw_hub0_dev_v1\t{x}\t{v}" for x, v in (("q1", 0.5), ("q2", 0.1))]
    (b / "per_query.tsv").write_text("\n".join(rows) + "\n")
    monkeypatch.setattr(repair_report, "ROOT", tmp_path)
    r = repair_report.reach("dev")
    assert r["seeds_changed"] == 1 and r["queries"] == [{"qid": "q2", "scored": True, "repaired": 0.4, "raw": 0.1}]
    assert r["scored_queries"] == 2 and r["scored_queries_identical"] == 1
