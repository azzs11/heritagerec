"""Tests for the region and period seeds of the graph runs (src/graph_retrieval/region_period.py, decision 0039)."""

from src.graph_retrieval.ppr import parse_seeds
from src.graph_retrieval.region_period import find_centuries, find_regions, normalise, seeds

REGIONS = {
    "Q863038": {"forms": [normalise(f) for f in ("Northeast India", "North-east India", "पूर्वोत्तर भारत")],
                "members": ["Q1164", "Q1165"]},
    "Q1151572": {"forms": [normalise(f) for f in ("East India", "Eastern India", "ಪೂರ್ವ ಭಾರತ")], "members": ["Q22048"]},
    "Q29024970": {"forms": [normalise(f) for f in ("Central India", "ಮಧ್ಯ ಭಾರತ")], "members": ["Q1188", "Q999"]},
}  # fmt: skip
KNOWN = set(range(-3, 22)) - {0}


def test_regions_take_the_longest_form_and_the_adjective():
    assert find_regions("North-East Indian art before 600 CE", REGIONS) == ["Q863038"]  # not also East India
    assert find_regions("19th-20th century East Indian temples", REGIONS) == ["Q1151572"]
    assert find_regions("पूर्वोत्तर भारत में वस्त्र", REGIONS) == ["Q863038"]
    assert find_regions("ಮಧ್ಯ ಭಾರತದ ಚಿತ್ರಕಲೆ", REGIONS) == ["Q29024970"]  # Kannada case ending
    assert find_regions("records of the East India Company", REGIONS) == []  # the company, not the region


def test_periods_become_centuries():
    assert find_centuries("Rulers of East India 1200-1550 CE", KNOWN) == [13, 14, 15, 16]
    assert find_centuries("(600–1200 CE)", KNOWN) == list(range(7, 13))
    assert find_centuries("inscriptions coins 1800-1947", KNOWN) == [19, 20]
    assert find_centuries("19th-20th century temples", KNOWN) == [19, 20]
    assert find_centuries("pre-600 CE forts", KNOWN) == [-3, -2, -1, 1, 2, 3, 4, 5, 6]
    assert find_centuries("दक्षिण भारतीय संगीत परंपराएँ 600 ईस्वी से पहले", KNOWN) == [-3, -2, -1, 1, 2, 3, 4, 5, 6]
    assert find_centuries("Kathakali dance history", KNOWN) == []


def test_seeds_drop_india_and_weight_each_group_equally():
    nodes = {"Q1164", "Q1165", "Q42", "century:19", "century:20"}
    s = seeds({"Q668": 1.0, "Q42": 1.0}, "North-East India coins 1800-1947", REGIONS, nodes)
    assert "Q668" not in s and abs(sum(s.values()) - 1) < 1e-9
    assert s["Q42"] == 1 / 3 and s["Q1164"] == s["Q1165"] == 1 / 6 and s["century:19"] == 1 / 6
    assert seeds({"Q668": 1.0}, "Indian temples", REGIONS, nodes) == {}  # India alone is no seed
    assert "century:19" not in seeds({}, "North-East India 1800-1947", REGIONS, nodes, periods=False)
    assert parse_seeds("Q1:0.5;century:16:0.25;century:17") == {"Q1": 0.5, "century:16": 0.25, "century:17": 1.0}
