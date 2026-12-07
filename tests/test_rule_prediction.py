"""Tests for src.graph.rule_prediction: reading AnyBURL's output, ranking from it, and choosing what to complete."""

from src.graph import link_prediction as lp
from src.graph import rule_prediction as rp


def test_read_predictions_parses_heads_and_tails(tmp_path):
    path = tmp_path / "pred"
    path.write_text("Q1 P131 Q2\nHeads: Q3\t0.5\tQ4\t0.25\nTails: Q2\t0.9\n", encoding="utf-8")
    preds = rp.read_predictions(path)
    assert preds == {("Q1", "P131", "Q2"): {"head": {"Q3": 0.5, "Q4": 0.25}, "tail": {"Q2": 0.9}}}


def test_read_predictions_accepts_an_empty_side(tmp_path):
    path = tmp_path / "pred"
    path.write_text("Q1 P131 Q2\nHeads: \nTails: Q2\t0.9\n", encoding="utf-8")
    assert rp.read_predictions(path)[("Q1", "P131", "Q2")]["head"] == {}


def test_ranks_for_puts_unlisted_nodes_below_every_candidate(tmp_path):
    nodes = ["Q1", "Q2", "Q3", "Q4"]
    ranker = lp.Ranker(nodes, [("Q1", "P131", "Q2")])
    path = tmp_path / "pred"
    path.write_text("Q1 P131 Q2\nHeads: \nTails: Q3\t0.9\tQ2\t0.5\n", encoding="utf-8")
    ranks = rp.ranks_for(path, [("Q1", "P131", "Q2")], ranker)
    assert ranks["tail"] == [2.0]  # Q3 above, Q4 unlisted below
    assert ranks["head"][0] > 1  # no head listed: a tie among every candidate


def test_completion_tasks_cover_only_entities_of_the_relations_head_type(monkeypatch):
    monkeypatch.setattr(rp, "MIN_RELATION_EDGES", 2)
    edges = [("S1", "P131", "D1"), ("S2", "P131", "D1"), ("doc:1", "about", "S3")]
    types = {"S1": "site", "S2": "site", "S3": "site", "D1": "place", "P1": "person", "doc:1": "document"}
    tasks = rp.completion_tasks(edges, types)
    assert tasks == [("S3", "P131", "S3")]  # the site lacking P131; not the person, place or document


def test_read_explanations_keeps_the_rule_of_each_tail_including_ties(tmp_path):
    path = tmp_path / "expl"
    path.write_text(
        "S1 P131 S1\nHeads:\nX 0.1 [1](1) -> { Q9 } with explanation: 5\t1\t0.2\tP131(Q9,Y) <= about(A,Y)\n"
        "Tails:\nX 0.6 [1](1) -> { D1 } with explanation: 245\t152\t0.62\tP131(X,Y) <= P276(X,A), P131(A,Y)\n"
        "O 0.01 [2](2) -> { D2 D3 } with explanation: 10\t1\t0.1\tP131(X,Y) <= P276(X,Y)\n",
        encoding="utf-8",
    )
    why = rp.read_explanations(path)
    assert set(why[("S1", "P131")]) == {"D1", "D2", "D3"}  # heads are ignored
    assert why[("S1", "P131")]["D1"] == {"rule": "P131(X,Y) <= P276(X,A), P131(A,Y)", "correct": 152, "predicted": 245}


def test_rule_in_words_names_the_prediction_and_leaves_other_variables_open():
    name = {"S1": "Site", "D1": "District"}
    words = rp.rule_in_words("P131(X,Y) <= P276(X,A), P131(A,Y)", "S1", "D1", name)
    assert words == (
        '"Site" location some A, some A located in the administrative entity "District" '
        '=> "Site" located in the administrative entity "District"'
    )
