"""Tests for src.graph.path_repair: which entities lost their P131 edge, how the chain is climbed, and reach."""

from src.graph import path_repair as pr


def claim(target: str) -> dict:
    return {
        "rank": "normal",
        "mainsnak": {"snaktype": "value", "datatype": "wikibase-item", "datavalue": {"value": {"id": target}}},
    }


def test_lost_finds_entities_whose_p131_points_only_outside_the_graph():
    types = {"S1": "site", "S2": "site", "S3": "site", "D1": "place", "doc:1": "document"}
    edges = [("S1", "P131", "D1"), ("doc:1", "about", "S2")]
    entities = {
        "S1": {"claims": {"P131": [claim("D1")]}},
        "S2": {"claims": {"P131": [claim("V9")]}},  # its village is not in the graph
        "S3": {"claims": {}},  # no P131 in Wikidata: nothing to repair
    }
    assert pr.lost(entities, types, edges) == {"S2": ["V9"]}


def test_climb_stops_at_the_first_graph_node_on_the_chain():
    parents = {"V9": ["B1"], "B1": ["D1"], "D1": ["ST"]}
    assert pr.climb(["V9"], parents, {"D1", "ST"}) == ("D1", 3)
    assert pr.climb(["V9"], parents, {"X"}) is None


def test_climb_gives_up_after_max_steps():
    parents = {f"L{i}": [f"L{i + 1}"] for i in range(10)}
    assert pr.climb(["L0"], parents, {"L9"}) is None


def test_within_two_counts_seed_neighbour_entity_paths():
    nb = {"D1": {"S1"}, "S1": {"D1", "X"}, "X": {"S1"}}
    assert pr.within_two({"S1"}, {"D1"}, nb)  # seed -> entity
    assert pr.within_two({"X"}, {"D1"}, nb)  # seed -> S1 -> X
    nb = {"D1": set(), "S1": set(), "X": set()}
    assert not pr.within_two({"X"}, {"D1"}, nb)
