"""Tests for src.graph_retrieval.kge: how document scores mix seeds, and which edges are proposed."""

import numpy as np
import pytest

from src.graph_retrieval import kge


class Stub:
    """A stand-in for Embedded with fixed scores: no model is trained in the tests."""

    def __init__(self, ids: list[str], head_scores: dict, tail_scores: dict):
        self.ids = ids
        self.e = {n: i for i, n in enumerate(ids)}
        self._heads, self._tails = head_scores, tail_scores

    def heads(self, relation, tail):
        return np.array(self._heads[(relation, tail)], dtype=float)

    def tails(self, pairs):
        return np.array([self._tails[p] for p in pairs], dtype=float)


def test_document_scores_mix_seeds_by_weight_and_use_in_period_for_centuries():
    ids = ["d1", "d2", "Q1", "century:12"]
    stub = Stub(ids, {("about", "Q1"): [5, 0, 0, 0], ("in_period", "century:12"): [0, 5, 0, 0]}, {})
    docs = np.array([0, 1])
    x = kge.document_scores(stub, docs, {"Q1": 3.0, "century:12": 1.0, "Q404": 1.0})
    assert x.sum() == pytest.approx(1.0)
    assert x[0] > x[1]  # Q1 carries three quarters of the weight; the unknown seed is ignored
    assert kge.document_scores(stub, docs, {"Q404": 1.0}).tolist() == [0.0, 0.0]


def test_predictions_skip_existing_and_already_linked_pairs_and_stay_in_the_relations_range():
    ids = ["A", "B", "X", "Y", "Z"]
    edges = [("A", "P131", "X"), ("B", "P131", "Y"), ("A", "P361", "Y")]
    # A's best tail is X (exists), then Y (already linked to A by P361): nothing new is left for A.
    # B's best tail is X; Z is never a P131 tail, so it is out of range even with the highest score.
    tails = {("A", "P131"): [0, 0, 9, 8, 99], ("B", "P131"): [0, 0, 7, 1, 99], ("A", "P361"): [0, 0, 0, 1, 0]}
    preds = kge.predictions(Stub(ids, {}, tails), edges)
    assert [(p["head"], p["relation"], p["tail"]) for p in preds] == [("B", "P131", "X")]
    assert 0.5 < preds[0]["probability"] < 1.0


def test_select_shares_the_layer_across_relations_by_their_size():
    edges = [("a", "P131", f"x{i}") for i in range(8)] + [("b", "P84", "y0"), ("c", "P84", "y1")]
    preds = [{"head": f"h{i}", "relation": "P84", "tail": "y0", "probability": 0.9} for i in range(5)]
    preds += [{"head": f"g{i}", "relation": "P131", "tail": "x0", "probability": 0.1} for i in range(10)]
    chosen = kge.select(preds, 5, edges)
    assert [p["relation"] for p in chosen].count("P131") == 4 and len(chosen) == 5
