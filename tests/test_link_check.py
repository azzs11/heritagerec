"""Tests for src.corpus.link_check: the hand check of object-to-entity links and its summary."""

import pytest

from src.corpus.link_check import summarise


def test_precision_over_checked_rows_only():
    rows = [{"layer": "2", "field": "place", "correct": c} for c in ("yes", "yes", "no", "")]
    rows.append({"layer": "1", "field": "museum link", "correct": ""})
    out = summarise(rows)
    assert out["layer 2: place"]["checked"] == 3 and out["layer 2: place"]["precision"] == pytest.approx(0.667)
    assert out["layer 2: place"]["unchecked"] == 1
    assert "precision" not in out["layer 1: museum link"]


def test_bad_mark_is_refused():
    with pytest.raises(SystemExit):
        summarise([{"layer": "2", "field": "place", "correct": "maybe"}])
