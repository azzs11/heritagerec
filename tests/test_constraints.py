"""Tests for the graph integrity constraints (src/graph/constraints.py, decision 0043)."""

from src.graph.constraints import check_entities, check_names, inside_india


def claim(prop_value):
    datatype = "wikibase-item" if "id" in prop_value else "globe-coordinate"
    snak = {"snaktype": "value", "datatype": datatype, "datavalue": {"value": prop_value}}
    return [{"rank": "normal", "mainsnak": snak}]


def test_a_point_outside_india_and_a_foreign_located_in_are_flagged():
    assert inside_india(12.8, 79.7) and not inside_india(53.4, -2.96)
    raw = {
        "Q1": {"claims": {"P17": claim({"id": "Q668"}), "P625": claim({"latitude": 53.4, "longitude": -2.96,
               "globe": "http://www.wikidata.org/entity/Q2"}), "P131": claim({"id": "Q2"})}},
        "Q2": {"claims": {"P17": claim({"id": "Q145"})}},
    }  # fmt: skip
    found = {v["constraint"] for v in check_entities(raw)}
    assert found == {"C1", "C5"}


def test_alias_collisions_and_shared_labels_are_flagged():
    gaz = [
        {"qid": "Q668", "label": {"kn": "ಭಾರತ"}, "names": {"kn": ["ಭಾರತ"]}},
        {"qid": "Q1800", "label": {"kn": "ಕೊಚ್ಚಿ"}, "names": {"kn": ["ಕೊಚ್ಚಿ", "ಭಾರತ"]}},
        {"qid": "Q10086", "label": {"kn": "ಮೈಸೂರು"}, "names": {"kn": ["ಮೈಸೂರು"]}},
        {"qid": "Q591781", "label": {"kn": "ಮೈಸೂರು"}, "names": {"kn": ["ಮೈಸೂರು"]}},
    ]
    v = check_names(gaz)
    c2 = [x for x in v if x["constraint"] == "C2"]
    c3 = [x for x in v if x["constraint"] == "C3"]
    assert c2 == [{"constraint": "C2", "entities": ["Q1800"], "label_of": ["Q668"], "language": "kn", "name": "ಭಾರತ"}]
    assert [x["entities"] for x in c3] == [["Q10086", "Q591781"]]
