"""Tests for src.benchmark.primary: the six tests of the frozen plan and one Holm correction across them."""

import pytest

from src.benchmark import primary


def family_values():
    qs = [{"qid": f"q{i}", "language": "hi" if i < 4 else "en", "target_entity": "Q1" if i % 2 else ""}
          for i in range(8)]  # fmt: skip
    ids = [q["qid"] for q in qs]
    ndcg = {f"{s}_dev_v1": {q: 0.5 for q in ids} for s in ("bm25", "bge_m3_all", "bge_m3_all_translate")}
    ndcg["bge_m3_all_translate_dev_v1"] = {q: 0.5 for q in ids[:4]}
    ndcg["bge_reranker_rp_dev_v1"] = {q: 0.7 for q in ids}
    # Graph beats BM25 by 0.2 on entity queries and loses by 0.2 on the rest.
    ndcg["ppr_rp_hub0_dev_v1"] = {q["qid"]: 0.7 if q["target_entity"] else 0.3 for q in qs}
    recall = {f"{s}_dev_v1": {q: 0.4 for q in ids} for s in ("rrf_text", "rrf_ent")}
    recall["rrf_rp_hub0_dev_v1"] = {q: 0.6 for q in ids}
    return qs, {primary.NDCG: ndcg, primary.RECALL: recall}


def test_six_tests_with_holm():
    qs, values = family_values()
    rows = {r["hypothesis"]: r for r in primary.run(values, qs, "dev")}
    assert list(rows) == ["H1", "H2", "H3", "H4", "H5", "H6"]
    assert rows["H5"]["queries"] == 4  # Hindi and Kannada only
    assert rows["H5"]["baseline"] == "bge_m3_all_translate_dev_v1"
    assert rows["H2"]["difference"] == pytest.approx(0.2)
    assert rows["H6"]["difference"] == pytest.approx(0.4) and rows["H6"]["groups"] == [4, 4]
    assert all(r["p_holm"] >= r["p"] for r in rows.values())


def test_missing_system_is_refused():
    qs, values = family_values()
    del values[primary.NDCG]["bm25_dev_v1"]
    with pytest.raises(SystemExit):
        primary.run(values, qs, "dev")
