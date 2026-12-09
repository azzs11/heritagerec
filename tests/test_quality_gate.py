"""Tests for the quality gate (scripts/quality_gate.py) that need no index: the stored baseline agrees with the
committed dev evaluation, and the gate refuses inputs other than the ones the baseline was measured on."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("quality_gate", ROOT / "scripts/quality_gate.py")
assert spec and spec.loader
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def test_the_baseline_is_the_committed_dev_evaluation():
    base = json.loads(gate.BASELINE.read_text(encoding="utf-8"))
    summary = json.loads(gate.SUMMARY.read_text(encoding="utf-8"))
    assert base["source"]["sha256"] == gate.sha256(gate.SUMMARY), "rebuild the baseline: quality_gate.py baseline"
    assert summary["split"] == "dev" and base["queries"] == summary["inputs"]["queries"]
    assert base["qrels"] == summary["inputs"]["qrels"]
    assert base["measures"] == ["nDCG@10", "R(rel=2)@100"]
    for name in ("bm25_dev_v1", "bm25_rm3_dev_v1"):
        for m in base["measures"]:
            assert base["systems"][name][m] == summary["systems"][name]["measures"][m]["mean"]
        assert base["systems"][name]["run_sha256"] == summary["systems"][name]["sha256"]


def test_the_baseline_is_measured_on_the_dev_files_in_the_repository():
    base = json.loads(gate.BASELINE.read_text(encoding="utf-8"))
    assert base["queries"]["file"] == "data/queries/dev_v1.tsv"
    assert base["queries"]["sha256"] == gate.sha256(gate.QUERIES)
    assert base["qrels"]["sha256"] == gate.sha256(gate.QRELS)


def test_a_changed_query_file_is_refused_before_anything_runs(tmp_path, monkeypatch):
    changed = tmp_path / "data/queries/dev_v1.tsv"
    changed.parent.mkdir(parents=True)
    changed.write_text(gate.QUERIES.read_text(encoding="utf-8") + "q999\ten\textra query\n", encoding="utf-8")
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "QUERIES", changed)
    monkeypatch.setattr(gate, "retrieve", lambda out: pytest.fail("retrieval ran on refused inputs"))
    assert gate.check(tmp_path / "out") == 2


def test_any_query_file_but_dev_is_refused(tmp_path, monkeypatch):
    # Same content under another name: the gate checks the file it was given, not only its bytes.
    other = tmp_path / "data/queries/test_v1.tsv"
    other.parent.mkdir(parents=True)
    other.write_bytes(gate.QUERIES.read_bytes())
    (tmp_path / "data/qrels").mkdir(parents=True)
    (tmp_path / "data/qrels/dev_v1.qrels").write_bytes(gate.QRELS.read_bytes())
    (tmp_path / "results/benchmark").mkdir(parents=True)
    (tmp_path / "results/benchmark/gate_baseline.json").write_bytes(gate.BASELINE.read_bytes())
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "BASELINE", tmp_path / "results/benchmark/gate_baseline.json")
    monkeypatch.setattr(gate, "QUERIES", other)
    monkeypatch.setattr(gate, "QRELS", tmp_path / "data/qrels/dev_v1.qrels")
    monkeypatch.setattr(gate, "retrieve", lambda out: pytest.fail("retrieval ran on refused inputs"))
    assert gate.check(tmp_path / "out") == 2
