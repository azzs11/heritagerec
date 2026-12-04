"""Tests for src.benchmark.error_analysis: hop distances from the seeds and the order of the grouping rules."""

from src.benchmark.error_analysis import adjacency, classify, distances

#  seed - e1 - d1      seed - e2 - e3 - d2      d3 (no edges)
PAIRS = {("e1", "seed"), ("d1", "e1"), ("e2", "seed"), ("e2", "e3"), ("d2", "e3")}
DOCS = {"d1": True, "d2": True, "d3": True, "seed": False, "e1": False, "e2": False, "e3": False}


def test_distances_count_steps_from_the_nearest_seed():
    d = distances(adjacency(PAIRS), ["seed"])
    assert d["seed"] == 0 and d["d1"] == 2 and d["d2"] == 3 and "d3" not in d


def test_a_query_without_seeds_has_nowhere_to_start():
    assert classify([], ["d1"], adjacency(PAIRS), DOCS)["group"] == "no seeds"


def test_relevant_documents_with_no_edges_are_off_the_graph():
    assert classify(["seed"], ["d3"], adjacency(PAIRS), DOCS)["group"] == "off graph"


def test_the_nearest_relevant_document_decides_near_or_far():
    adj = adjacency(PAIRS)
    near = classify(["seed"], ["d1", "d2"], adj, DOCS)
    assert near["group"] == "near" and near["nearest_relevant"] == 2 and near["documents_as_close"] == 1
    assert classify(["seed"], ["d2"], adj, DOCS)["group"] == "far"


def test_many_documents_as_close_make_a_crowded_query():
    pairs = PAIRS | {(f"x{i}", "e1") for i in range(11)}
    docs = DOCS | {f"x{i}": True for i in range(11)}
    out = classify(["seed"], ["d1"], adjacency(pairs), docs)
    assert out["group"] == "crowded" and out["documents_as_close"] == 12
