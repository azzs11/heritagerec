"""Tests for src.benchmark.subsets: the query subsets the secondary hypotheses are evaluated on."""

from src.benchmark import subsets


def test_repair_subset_is_queries_whose_seeds_differ(tmp_path, monkeypatch):
    (tmp_path / "dev_v1_rp_raw_seeds.tsv").write_text("q1\tQ1\nq2\tQ2\nq3\t\n", encoding="utf-8")
    (tmp_path / "dev_v1_rp_seeds.tsv").write_text("q1\tQ1\nq2\tQ9\nq3\tQ3\n", encoding="utf-8")
    (tmp_path / "dev_v1.tsv").write_text("q1\ten\ta\nq2\ten\tb\nq3\thi\tc\n", encoding="utf-8")
    monkeypatch.setattr(subsets, "QUERIES", tmp_path)
    assert subsets.repair("dev") == {"q2", "q3"}
    subsets.write("dev", "repair", {"q2", "q3"})
    assert (tmp_path / "dev_v1_repair.tsv").read_text(encoding="utf-8") == "q2\ten\tb\nq3\thi\tc\n"
