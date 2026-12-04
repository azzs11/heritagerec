"""Tests for src.benchmark.findings: verdicts, p-value wording, the plan's statements and the README section."""

import pytest

from src.benchmark import findings
from src.benchmark.findings import family, plan_rows, pval, verdict


def test_a_one_sided_hypothesis_is_supported_only_in_its_predicted_direction():
    assert verdict("H2", 0.09, 0.001) == "supported"
    assert verdict("H2", -0.09, 0.001) == "opposite direction"
    assert verdict("H2", 0.09, 0.2) == "not shown"


def test_the_two_sided_hypothesis_reports_which_way_it_differs():
    assert verdict("H1", -0.09, 0.002) == "differs: graph lower"
    assert verdict("H1", 0.09, 0.002) == "differs: graph higher"
    assert verdict("H1", -0.09, 0.3) == "not shown"


def test_small_p_values_are_written_as_a_bound():
    assert pval(0.0002) == "< 0.001"
    assert pval(0.0214) == "0.021"


@pytest.mark.parametrize(
    "run, expected",
    [
        ("bm25_ent_a050", "Words"),
        ("bge_m3_all_facets", "Meaning (dense)"),
        ("ppr_rp_hub0", "Graph"),
        ("rrf_text", "Fusion"),
        ("bge_reranker_rp", "Reranking"),
        ("ltr_rp_ce_nograph", "Reranking"),
    ],
)
def test_every_run_falls_in_one_family(run, expected):
    assert family(run) == expected


def test_the_plan_statements_are_read_from_the_frozen_plan():
    rows = plan_rows()
    assert {f"H{i}" for i in range(1, 7)} <= set(rows)
    assert "BM25" in rows["H1"]
    assert "S10" in rows


def test_only_the_marked_readme_section_is_replaced(tmp_path, monkeypatch):
    readme = tmp_path / "README.md"
    readme.write_text("intro\n<!-- results:start -->\nold\n<!-- results:end -->\noutro\n", encoding="utf-8")
    monkeypatch.setattr(findings, "README", readme)
    findings.update_readme("new table")
    assert (
        readme.read_text(encoding="utf-8") == "intro\n<!-- results:start -->\nnew table\n<!-- results:end -->\noutro\n"
    )


def test_a_readme_without_markers_is_refused(tmp_path, monkeypatch):
    readme = tmp_path / "README.md"
    readme.write_text("no markers here\n", encoding="utf-8")
    monkeypatch.setattr(findings, "README", readme)
    with pytest.raises(SystemExit):
        findings.update_readme("new table")


def test_the_readme_results_are_exactly_what_the_committed_files_give(tmp_path):
    # Rebuilds the README's results block from the committed evaluation files, as `findings --readme` does, and
    # compares it with the README: a result file changed without regenerating the README fails here.
    statements = findings.plan_rows()
    prim = findings.primary("test")
    summary, rows = findings.systems("test")
    built = findings.headline("test", prim, rows, findings.judging("test"), summary, statements)
    readme = findings.README.read_text(encoding="utf-8")
    block = readme.split("<!-- results:start -->\n", 1)[1].split("\n<!-- results:end -->", 1)[0]
    assert block == built
    report = findings.report("test", prim, rows, findings.secondary("test", summary), findings.judging("test"),
                             summary, statements)  # fmt: skip
    assert "## Secondary hypotheses" in report and "../../docs/figures/" in report
    findings.figure_primary(prim, tmp_path / "primary.svg")
    assert (tmp_path / "primary.svg").read_text().startswith("<?xml")
