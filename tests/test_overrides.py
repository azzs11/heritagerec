"""Tests for the hand overrides of Wikidata values (src/corpus/overrides.py, docs/data_notes.md section 10)."""

import gzip
import json

from src.corpus import overrides
from src.graph_retrieval import linker


def test_table_names_sources_not_values():
    for r in overrides.rows():
        assert r["source"] in {"enwiki", "wikidata_latitude+enwiki_longitude", "none"}
        assert not any(ch.isdigit() for ch in r["source"]) and r["decided_by"].startswith("author")


def test_a_dropped_label_no_longer_links(tmp_path, monkeypatch):
    wrong = "ಕಾಲ್ಕಾ-ಶಿಮ್ಲಾ ಪರ್ವತ ರೈಲುಮಾರ್ಗ"
    path = tmp_path / "gaz.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        entry = {"qid": "Q752091", "type": "site", "label": {"kn": wrong, "en": "Konark Sun Temple"},
                 "names": {"en": ["Konark Sun Temple"], "kn": [wrong]}}  # fmt: skip
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    monkeypatch.setattr(linker, "dropped_labels", lambda: {"Q752091": {"kn"}})
    g = linker.load(path)
    assert "kn" not in g.labels["Q752091"]["labels"] and not g.names["Q752091"]["kn"]
    assert not linker.link(wrong, g)["seeds"]
    assert linker.link("Konark Sun Temple", g)["seeds"]
