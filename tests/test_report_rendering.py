"""Tests for how the post hoc reports render their numbers and refuse inconsistent inputs.

Each report is built from a small hand-made result, so the wording, signs and rounding a reader sees are checked
without reading or overwriting the committed result files.
"""

import json

import pytest

from src.benchmark import costs, error_analysis, seed_specificity, sensitivity
from src.graph import repair_report

TEST = {"hypothesis": "H1", "measure": "R(rel=2)@100", "queries": 10, "difference": -0.1, "ci95": [-0.2, -0.01],
        "p": 0.01, "p_holm": 0.03}  # fmt: skip


def test_sensitivity_names_the_level_in_the_recall_measure_and_says_what_is_significant():
    six = [dict(TEST, hypothesis=f"H{i}") for i in range(1, 7)]
    six[5] = {**six[5], "groups": [3, 7], "p_holm": 0.2}
    del six[5]["ci95"]
    levels = {"frozen": {"relevant_from": 2, "scorable_queries": 10, "tests": six},
              "looser": {"relevant_from": 1, "scorable_queries": 12, "tests": six}}  # fmt: skip
    md = sensitivity.markdown("test", {"generated": "2026-12-04T00:00:00Z", "levels": levels})
    assert "R(rel=1)@100" in md and "R(rel=2)@100" in md
    assert "| H1 | -, significant | -, significant |" in md
    assert "| H6 | -, not significant | -, not significant |" in md
    assert "(groups 3 / 7)" in md


def test_sensitivity_stops_when_the_frozen_level_does_not_reproduce_the_primary_tests(tmp_path, monkeypatch):
    (tmp_path / "primary_test_v1.json").write_text(json.dumps({"tests": [TEST]}))
    monkeypatch.setattr(sensitivity, "RESULTS", tmp_path)
    sensitivity.check_frozen([dict(TEST)], "test")
    with pytest.raises(SystemExit, match="H1 difference"):
        sensitivity.check_frozen([dict(TEST, difference=-0.2)], "test")


def router_result():
    rule = {"split": "dev", "fitted": "2026-12-04T00:00:00Z", "measure": "N1", "threshold": 17,
            "correlations": [{"measure": "N1", "queries": 30, "spearman_rho": -0.2, "p": 0.25}]}  # fmt: skip
    return {"generated": "2026-12-04T00:00:00Z", "split": "test", "rule": rule, "queries": 158, "routed_to_graph": 32,
            "means": {"BM25": 0.446, "graph": 0.352, "routed": 0.478},
            "tests": [{"comparison": "routed - BM25", "difference": 0.032, "ci95": [0.009, 0.058], "p": 0.0076,
                       "p_holm": 0.0076}],
            "correlations": [{"measure": "N1", "queries": 147, "spearman_rho": -0.284, "p": 0.0014}]}  # fmt: skip


def test_the_router_report_states_the_rule_and_where_it_was_fitted():
    md = seed_specificity.markdown(router_result())
    assert "N1 <= 17" in md and "fitted on dev" in md
    assert "| routed - BM25 | +0.032 [+0.009, +0.058] |" in md
    assert "32 routed to the graph" in md


def test_the_router_refuses_to_be_applied_to_the_split_it_was_fitted_on(tmp_path, monkeypatch):
    rule = tmp_path / "rule.json"
    rule.write_text(json.dumps({"split": "test"}))
    monkeypatch.setattr(seed_specificity, "RULE", rule)
    with pytest.raises(SystemExit, match="other than"):
        seed_specificity.apply("test")


def test_the_router_fit_picks_the_threshold_with_the_best_routed_mean(tmp_path, monkeypatch):
    graph = {"a": 0.9, "b": 0.8, "c": 0.0, "d": 0.1}
    text = {"a": 0.2, "b": 0.3, "c": 0.7, "d": 0.6}
    sizes = {"a": {"N1": 2, "N2": 5}, "b": {"N1": 4, "N2": 9}, "c": {"N1": 50, "N2": 80}, "d": {"N1": 60, "N2": 90}}
    monkeypatch.setattr(seed_specificity, "scores", lambda split: (graph, text))
    monkeypatch.setattr(seed_specificity, "neighbourhoods", lambda split: sizes)
    monkeypatch.setattr(seed_specificity, "RULE", tmp_path / "rule.json")
    rule = seed_specificity.fit("dev")
    assert (rule["measure"], rule["threshold"]) == ("N1", 4)  # graph for a and b, BM25 for c and d
    assert rule["routed_mean"] == pytest.approx((0.9 + 0.8 + 0.7 + 0.6) / 4)
    assert json.loads((tmp_path / "rule.json").read_text())["threshold"] == 4


def test_the_error_analysis_report_shows_counts_and_reads_singular_steps():
    case = {"qid": "q1", "why": "largest loss, near", "text": "Hampi", "language": "en", "query_type": "simple",
            "graph": 0.2, "text_score": 0.9, "difference": -0.7, "seeds": ["Hampi"], "seed_count": 1, "relevant": 2,
            "relevant_linked": 2, "nearest_relevant": 1, "documents_as_close": 3,
            "graph_top3": [{"title": "Hampi", "grade": 3}], "text_top3": []}  # fmt: skip
    counts = dict.fromkeys(error_analysis.GROUPS, 0) | {"near": 1, "total": 1}
    r = {"generated": "2026-12-04T00:00:00Z", "split": "test", "graph_run": "g", "text_run": "t",
         "outcomes": {"graph loses": counts}, "groups": {"near": {"queries": 1, "graph_mean": 0.2, "text_mean": 0.9,
         "mean_difference": -0.7}}, "documents_as_close_median": 3, "rules": {"near_steps": 2}, "cases": [case]}  # fmt: skip
    md = error_analysis.markdown(r)
    assert "nearest 1 step;" in md and "| graph loses | 0 | 0 | 0 | 0 | 1 | 1 |" in md
    assert "- BM25 top 3: nothing returned" in md


def test_the_cost_report_converts_seconds_to_hours_and_totals_the_judge():
    r = {"generated": "2026-12-04T00:00:00Z",
         "judging": [{"file": "j.jsonl", "pairs": 2000, "usd": 0.5, "usd_per_1000_pairs": 0.25, "input_tokens": 10,
                      "output_tokens": 2, "models": ["m"]}],
         "judging_total": {"pairs": 2000, "usd": 0.5},
         "encoding": [{"file": "results/retrieval/dense_x_v1.json", "model": "x", "passages": 10, "seconds": 7200,
                       "device": "cpu", "dtype": "float32"}],
         "reranking": [{"file": "results/retrieval/runs/r.json", "queries": 2, "pairs": 4, "seconds": 3600,
                        "seconds_per_query": 1800.0}]}  # fmt: skip
    md = costs.markdown(r)
    assert "| **All** | **2,000** | **0.50** |" in md
    assert "| dense_x_v1 | x | 10 | 2.00 | cpu | float32 |" in md
    assert "| r | 2 | 4 | 1.00 | 1800.0 |" in md


def test_the_repair_report_gives_precision_with_its_interval():
    c = {"meaning": "m", "found": 7, "handled": "author's budget sheet", "automatic_actions": 0, "reviewed": 7,
         "keep": 0, "repair": 0, "drop": 7, "precision": 1.0, "precision_ci95": repair_report.wilson(7, 7)}  # fmt: skip
    r = {"generated": "2026-12-04T00:00:00Z", "constraints": {"C5": c},
         "budget": {"size": 50, "reviewed": 7, "budgeted_violations": 7, "documents_in_reviewed": 9,
                    "documents_in_all_budgeted": 10, "document_share_reviewed": 0.9, "precision": 1.0,
                    "precision_ci95": repair_report.wilson(7, 7)},
         "reach": {"test": {"queries_with_seeds": 5, "seeds_changed": 0, "queries": [], "scored_queries": 5,
                            "scored_queries_identical": 5}}}  # fmt: skip
    md = repair_report.markdown(r)
    assert "| C5 | m | 7 |" in md and "100% [65%, 100%]" in md
    assert "| test | 5 | 0 | none | no |" in md
