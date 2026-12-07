"""Tests for src.graph.repair_difficulty: features on a toy graph, and the budget simulation."""

import numpy as np

from src.graph import repair_difficulty as rd


def toy():
    edges = [("A", "P131", "S"), ("B", "P131", "S"), ("A", "P361", "S"), ("C", "P131", "T"),
             ("d1", "about", "A"), ("d2", "about", "B")]  # fmt: skip
    meta = {
        "A": {"labels": {"en": {"value": "Fort"}, "hi": {}}, "descriptions": {"en": {"value": "a fort"}}, "claims": {"P1": [1, 2]}, "sitelinks": {"x": 1}},
        "B": {"labels": {"en": {"value": "Fort"}}, "descriptions": {}, "claims": {"P1": [1]}, "sitelinks": {}},
        "C": {"labels": {"en": {"value": "Lake"}}, "descriptions": {}, "claims": {}, "sitelinks": {}},
    }  # fmt: skip
    return rd.Graph(edges), meta, {"A": "site", "B": "site", "C": "place"}


def test_features_on_a_toy_graph():
    graph, meta, types = toy()
    f = rd.features({"ids": ["A", "B"], "documents": 2, "constraint": "C3"}, graph, meta, types)
    assert f["deg_min"] == 2 and f["deg_max"] == 3  # A has two relations to S and one document
    assert f["n1_min"] == 2 and f["n1_max"] == 2  # parallel edges count once as neighbours
    assert f["share_parent"] == 1.0 and f["path"] == 2 and f["overlap"] == 1 / 3
    assert f["label_similarity"] == 1.0 and f["types_agree"] == 1.0 and f["is_c5"] == 0.0
    assert f["en_descriptions"] == 0.5 and f["hi_kn_labels"] == 0.5 and f["statements_min"] == 1
    g = rd.features({"ids": ["A", "C"], "documents": 1, "constraint": "C5"}, graph, meta, types)
    assert g["path"] == rd.MAX_PATH + 1 and g["share_parent"] == 0.0 and g["is_c5"] == 1.0 and g["types_agree"] == 0.0


def test_budget_simulation_orders_and_counts():
    y = np.array([0, 1, 0, 1] * 13)[:50]
    docs = np.arange(50, 0, -1)
    prob = y.astype(float)
    sim = rd.simulate(y, docs, prob, [f"r{i:03d}" for i in range(50)])
    assert sim["oracle"][10]["errors"] == 10 and sim["model"][10]["errors"] == 10
    assert sim["documents_touched"][10] == {"errors": int(y[:10].sum()), "documents": int(docs[:10].sum())}
    assert sim["documents_touched"][50]["errors"] == sim["random"][50]["errors"]["mean"] == y.sum()
    assert (
        sim["random"][10]["errors"]["ci"][0]
        <= sim["random"][10]["errors"]["mean"]
        <= sim["random"][10]["errors"]["ci"][1]
    )
