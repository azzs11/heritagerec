"""Tests for src.graph.link_prediction: the leakage rule of the split, the shared ranking, the baselines."""

import numpy as np
import pytest

from src.graph import link_prediction as lp


def chain(n: int) -> list[lp.Triple]:
    """Entities Q0..Qn in a "located in" chain, each also the subject of a document, so no node is a leaf."""
    edges = [(f"Q{i}", "P131", f"Q{i + 1}") for i in range(n)]
    edges += [(f"doc:{i}", "about", f"Q{i}") for i in range(n + 1)]
    edges += [(f"doc:{i}b", "about", f"Q{i}") for i in range(n + 1)]
    return edges


def test_split_keeps_context_in_training_and_holds_out_only_typed_relations():
    parts = lp.split(chain(40), seed=1)
    held = parts["valid"] + parts["test"]
    assert held and all(r == "P131" for _, r, _ in held)
    assert all(r == "about" for _, r, _ in parts["context"])
    assert len(parts["context"]) == 82
    assert not set(held) & set(parts["train"])


def test_split_removes_inverse_and_near_duplicate_edges_of_held_out_pairs():
    edges = chain(40)
    edges += [(f"Q{i + 1}", "P527", f"Q{i}") for i in range(40)]  # inverse of every P131
    edges += [(f"Q{i}", "P276", f"Q{i + 1}") for i in range(40)]  # near-duplicate of every P131
    parts = lp.split(sorted(edges), seed=3)
    held_pairs = {lp.pair(t) for t in parts["valid"] + parts["test"]}
    assert held_pairs
    assert not {lp.pair(t) for t in parts["train"]} & held_pairs
    assert parts["leak_removed"]


def test_split_never_leaves_a_held_out_node_without_a_training_edge():
    # A star: every leaf has one edge only, so holding any edge out would strand its leaf.
    edges = [("Q0", "P131", f"Q{i}") for i in range(1, 30)]
    parts = lp.split(edges, seed=2)
    assert parts["valid"] == [] and parts["test"] == []
    assert parts["returned_to_train"] > 0


def test_realistic_rank_counts_ties_as_half_and_skips_excluded():
    scores = np.array([5.0, 3.0, 3.0, 3.0, 9.0])
    # Index 1 ties with 2 and 3; index 4 is higher but excluded; index 0 is higher.
    assert lp.realistic_rank(scores, 1, np.array([4])) == pytest.approx(1 + 1 + 2 / 2)
    assert lp.realistic_rank(scores, 4, np.array([], dtype=np.int64)) == 1.0


def test_ranker_filters_other_true_answers_and_the_anchor():
    nodes = ["A", "B", "C", "D"]
    known = [("A", "r", "B"), ("A", "r", "C")]
    ranker = lp.Ranker(nodes, known)
    # The anchor A and the other true tail C score higher, but both are filtered.
    scores = np.array([10.0, 1.0, 5.0, 0.0])
    assert ranker.rank(scores, ("A", "r", "B"), "tail") == 1.0
    # Head side for (A, r, C): the anchor C is filtered, B ranks above A, D ties with A.
    scores = np.array([0.0, 7.0, 9.0, 0.0])
    assert ranker.rank(scores, ("A", "r", "C"), "head") == 2.5


def test_heuristics_popularity_and_adamic_adar():
    nodes = ["A", "B", "C", "D", "E"]
    train = [("A", "r", "C"), ("B", "r", "C"), ("D", "r", "E"), ("A", "s", "D"), ("B", "s", "D")]
    h = lp.Heuristics(nodes, train)
    pop = h.popularity(("E", "r", "C"), "tail")
    assert pop.tolist() == [0, 0, 2, 0, 1]
    # A and B share neighbours C and D, so B scores above every other node for anchor A.
    aa = h.adamic_adar(("A", "r", "B"), "tail")
    assert int(np.argmax(np.delete(aa, 0))) + 1 == 1


def test_metrics_use_pykeen_and_skip_empty():
    m = lp.metrics([1.0, 2.0, 4.0])
    assert m["mrr"] == pytest.approx((1 + 0.5 + 0.25) / 3, abs=1e-4)
    assert m["hits@1"] == pytest.approx(1 / 3, abs=1e-4) and m["hits@3"] == pytest.approx(2 / 3, abs=1e-4)
    assert lp.metrics([]) == {"n": 0}


def test_trained_model_ranks_its_own_training_facts_first():
    """Guards against scoring the wrong relation: with inverse triples, score_t takes internal relation ids, and an
    earlier version of model_scores gave a model that had memorised its training facts an MRR of 0.15."""
    from pykeen.pipeline import pipeline

    nodes = [f"E{i}" for i in range(12)]
    train = [(f"E{i}", "r", f"E{(i * 5 + 1) % 12}") for i in range(12)] + [
        (f"E{i}", "s", f"E{(i + 3) % 12}") for i in range(12)
    ]
    tf, vf = lp.factories(nodes, train, train[:2])
    result = pipeline(
        training=tf,
        testing=vf,
        model="complex",  # DistMult is symmetric and cannot memorise these one-way relations
        model_kwargs={"embedding_dim": 16},
        loss="crossentropy",
        training_loop="lcwa",
        optimizer="adam",
        optimizer_kwargs={"lr": 0.05},
        training_kwargs={"num_epochs": 150, "batch_size": 32},
        random_seed=0,
        device="cpu",
        use_tqdm=False,
    )
    ranks = lp.evaluate_model(result.model, tf, train, lp.Ranker(nodes, train))
    assert lp.metrics(ranks["tail"] + ranks["head"])["mrr"] > 0.9
