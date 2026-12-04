"""Tests for src.benchmark.seed_specificity: the router's rule (graph for small neighbourhoods, BM25 otherwise)."""

from src.benchmark.seed_specificity import routed

GRAPH = {"q1": 0.9, "q2": 0.1, "q3": 0.5}
TEXT = {"q1": 0.2, "q2": 0.6, "q3": 0.4}


def test_the_router_takes_the_graph_only_for_small_neighbourhoods():
    sizes = {"q1": {"N1": 3}, "q2": {"N1": 40}, "q3": {"N1": 10}}
    assert routed(GRAPH, TEXT, sizes, "N1", 10) == {"q1": 0.9, "q2": 0.6, "q3": 0.5}


def test_a_query_without_seeds_always_goes_to_bm25():
    sizes = {"q1": {"N1": None}, "q2": {"N1": None}, "q3": {"N1": None}}
    assert routed(GRAPH, TEXT, sizes, "N1", 10**9) == TEXT


def test_a_negative_threshold_never_routes_to_the_graph():
    sizes = {"q1": {"N1": 0}, "q2": {"N1": 0}, "q3": {"N1": 0}}
    assert routed(GRAPH, TEXT, sizes, "N1", -1) == TEXT
