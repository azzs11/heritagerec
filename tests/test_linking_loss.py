"""Tests for src.benchmark.linking_loss: what is lost between the author's gold facets and the linker's seeds."""

import numpy as np

from src.benchmark import linking_loss


def test_groups_split_on_marked_entity(tmp_path):
    p = tmp_path / "facets.csv"
    p.write_text("qid,language,query,region,period,subject,entity,notes\n"
                 "q1,en,a,none,none,x,Khajuraho,\nq2,en,b,west India,none,y,,\n", encoding="utf-8")  # fmt: skip
    assert linking_loss.groups(p) == {"q1": "entity", "q2": "facets only"}


def test_table_loss_is_oracle_minus_linker_per_group():
    vals = {
        "oracle": {"q1": 0.9, "q2": 0.1, "q3": 0.5, "q4": 0.3},
        "linker": {"q1": 0.5, "q2": 0.3, "q3": 0.5, "q4": 0.5},
    }
    per_query = {m: vals for m in linking_loss.MEASURES}
    groups = {"q1": "entity", "q2": "facets only", "q3": "entity", "q4": "facets only"}
    out = linking_loss.table(per_query, groups, [("oracle", "linker")])
    assert out["entity"]["queries"] == 2 and out["facets only"]["queries"] == 2 and out["all"]["queries"] == 4
    loss = out["entity"]["linking_loss"]["oracle - linker"]["nDCG@10"]
    assert np.isclose(loss["mean"], 0.2)
    assert np.isclose(out["facets only"]["linking_loss"]["oracle - linker"]["nDCG@10"]["mean"], -0.2)
    assert np.isclose(out["all"]["means"]["nDCG@10"]["oracle"]["mean"], 0.45)
