"""Tests for src.benchmark.reproduce_check: which values are compared, and how differences are reported."""

from src.benchmark import reproduce_check as rc


def test_flatten_skips_run_specific_keys():
    flat = rc.flatten({"generated": "today", "commit": "abc", "systems": {"bm25": {"ndcg": 0.4}}, "list": [1, 2]})
    assert flat == {"/systems/bm25/ndcg": 0.4, "/list[0]": 1, "/list[1]": 2}


def test_differences_catch_changed_missing_and_added_values():
    before = {"f.json": {"/a": 0.5, "/b": 1, "/c": "x"}}
    after = {"f.json": {"/a": 0.5 + 1e-12, "/b": 2, "/d": "y"}}
    diffs = rc.differences(before, after)
    assert len(diffs) == 3  # /b changed, /c missing, /d added; /a within tolerance
    assert any(d.startswith("f.json/b") for d in diffs)


def test_readme_block_is_read_between_the_markers():
    text = "intro\n<!-- results:start -->\nTable\n<!-- results:end -->\nrest"
    assert rc.readme_block(text) == "Table"
