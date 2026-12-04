"""Tests for src.benchmark.costs: judge costs summed per file, reranking time per query, latency summaries."""

import json

from src.benchmark import costs


def test_judge_costs_are_summed_from_every_judgement_file(tmp_path):
    folder = tmp_path / "results/judging"
    (folder / "discarded").mkdir(parents=True)
    rows = [{"cost_usd": 0.0002, "input_tokens": 10, "output_tokens": 2, "model": "m"}] * 3
    (folder / "test_judgements_v1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (folder / "discarded/pilot.jsonl").write_text(json.dumps({"cost_usd": None, "model": "m"}) + "\n")
    out = {r["file"]: r for r in costs.judge_costs(tmp_path)}
    assert out["results/judging/test_judgements_v1.jsonl"]["pairs"] == 3
    assert out["results/judging/test_judgements_v1.jsonl"]["usd"] == 0.0006
    assert out["results/judging/test_judgements_v1.jsonl"]["input_tokens"] == 30
    assert out["results/judging/discarded/pilot.jsonl"]["usd"] == 0


def test_rerank_time_per_query_comes_from_the_run_report(tmp_path):
    runs = tmp_path / "results/retrieval/runs"
    runs.mkdir(parents=True)
    (runs / "bge_reranker_x_test_v1.json").write_text(json.dumps({"queries": 4, "seconds": 10.0, "pairs_scored": 8}))
    [row] = costs.rerank_times(tmp_path)
    assert row["seconds_per_query"] == 2.5 and row["pairs"] == 8


def test_latency_summary_uses_milliseconds_and_the_95th_percentile():
    s = costs.summary_ms([i / 1000 for i in range(1, 101)])
    assert s == {"queries": 100, "median_ms": 50.5, "p95_ms": 95.0, "max_ms": 100.0}
