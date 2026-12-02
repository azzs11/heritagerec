"""Tests for the type layer's matching rules (src/graph/type_layer.py, src/graph_retrieval/region_period.py, 0042)."""

from src.graph.type_layer import pick_class, singular_plural
from src.graph_retrieval.region_period import find_types


def test_terms_match_in_singular_and_plural():
    assert singular_plural("coins") == {"coins", "coin"}
    assert singular_plural("coin") == {"coin", "coins"}
    assert singular_plural("jewelries") == {"jewelries", "jewelry"}
    assert singular_plural("glass") == {"glass", "glasses"}  # "ss" is not a plural ending


def test_only_a_class_is_picked_never_a_single_object():
    info = {"Q1": {"superclasses": []}, "Q2": {"superclasses": ["Q9"]}}
    assert pick_class(["Q1", "Q2"], info) == "Q2"  # Q1 is one artwork labelled like the class
    assert pick_class(["Q1"], info) is None


def test_types_take_the_longest_name_and_each_word_once():
    index = {"coin": {"Q41207"}, "coins": {"Q41207"}, "jain temple": {"Q1"}, "temple": {"Q44539"}}
    assert find_types("North-East India inscriptions coins 1800-1947", index) == ["Q41207"]
    assert find_types("a Jain temple in Karnataka", index) == ["Q1"]  # not also the generic "temple"
