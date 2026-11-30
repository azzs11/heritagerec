"""Tests for the interim checkpoint report (src/benchmark/interim.py)."""

import json

from src.benchmark import interim


def test_missing_parts_say_what_they_wait_for_and_present_parts_come_from_their_files(tmp_path, monkeypatch):
    sources = {k: tmp_path / f"{k}.json" for k in interim.SOURCES}
    monkeypatch.setattr(interim, "SOURCES", sources)
    monkeypatch.setattr(interim, "ROOT", tmp_path)
    (tmp_path / "graph.json").write_text(
        json.dumps({"stats": {"nodes": 24006, "edges": 42990, "nodes_by_kind": {"document": 14485}}})
    )
    (tmp_path / "baselines.json").write_text(
        json.dumps(
            {
                "settings": {"primary": "nDCG@10"},
                "queries_scored": 39,
                "queries_without_relevant_judgement": ["q017"],
                "systems": {
                    "bm25_dev_v1": {
                        "measures": {"nDCG@10": {"mean": 0.41234, "ci95": [0.3, 0.5]}},
                        "unjudged_in_top10": 0,
                    }
                },
            }
        )
    )
    report = interim.gather()
    text = interim.markdown(report)
    assert text.count("INTERIM") == 1 and "dev split only" in text
    assert "24,006 nodes and 42,990 edges" in text
    assert "| bm25_dev_v1 | 0.412 [0.300, 0.500] | 0 |" in text
    assert "39 queries scored (1 without a relevant document)" in text
    assert "Not available yet: waits for `snapshot.json`" in text
    assert report["available"] == {k: k in ("graph", "baselines") for k in sources}


def test_coverage_and_translation_sections_read_their_files(tmp_path, monkeypatch):
    sources = {k: tmp_path / f"{k}.json" for k in interim.SOURCES}
    monkeypatch.setattr(interim, "SOURCES", sources)
    monkeypatch.setattr(interim, "ROOT", tmp_path)
    measure = {"k": 66, "n": 75, "share": 0.88, "ci95": [0.787, 0.936]}
    (tmp_path / "coverage_audit.json").write_text(
        json.dumps(
            {
                "progress": {"matched": 292, "none": 24},
                "strata": {"karnataka_state": {"measures": {"item on Wikidata": measure}}},
            }
        )
    )
    (tmp_path / "coverage_recheck.json").write_text(
        json.dumps({"agree": 20, "compared": 32, "share": 0.625, "ci95": [0.45, 0.77]})
    )
    (tmp_path / "translation_adequacy.json").write_text(
        json.dumps(
            {
                "by_language": {
                    "hi": {"adequate": 18, "of": 20, "share": 0.9, "ci95": [0.7, 0.97]},
                    "kn": {"adequate": 0, "of": 0, "share": None, "ci95": None},
                }
            }
        )
    )
    text = interim.markdown(interim.gather())
    assert "316 entries: 292 matched, 24 with no item" in text
    assert "| item on Wikidata | 88% [79%, 94%] |" in text
    assert "| English description | n/a |" in text  # a measure the file does not hold is shown as such
    assert "the same answer in 20 of 32 entries (62%" in text
    assert "| hi | 18 of 20 | 90% [70%, 97%] |" in text and "| kn |" not in text
