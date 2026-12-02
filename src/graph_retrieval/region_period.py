"""Region and period seeds for the graph runs (decision 0039, 2 Dec 2026).

The query grid (decision 0021) names a region and a period in most queries ("North-East India", "1550-1800 CE"),
but the gazetteer linker finds neither: it links the word "India" to Q668 and nothing else. A walk that starts at
India, the largest hub, ranks documents by popularity, so on the dev set PPR scored near zero on exactly these
queries. This module adds what the linker misses:

- Regions: the six regions of the grid, each linked to its Wikidata item. Surface forms are the item's labels and
  aliases in English, Hindi and Kannada (plus the adjective "...Indian"); the seeds are the members the item lists
  under "has part" (P527), taken as Wikidata states them on the day of the fetch and kept only if they are graph
  nodes. Two Kannada forms Wikidata lacks follow the pattern of the other Kannada labels (EXTRA_FORMS).
- Periods: year ranges, "before <year>" and explicit centuries become the graph's century nodes. A range's first
  year counts from the next year (600-1200 CE is the 7th to 12th century), its last year as written.

Raw Wikidata responses are saved like every other collector's (data/raw/regions_v1/).
"""

import re

from src.corpus.wikimedia import ROOT, Wikimedia

RAW = ROOT / "data/raw/regions_v1"
API = "https://www.wikidata.org/w/api.php"
# The grid's regions (src/queries/grid.py REGIONS), each with its Wikidata item; "pan-India" has none.
REGIONS = {
    "Q863038": "north-east India",
    "Q1151572": "east India",
    "Q1151567": "west India",
    "Q29024970": "central India",
    "Q1058785": "north India",
    "Q542146": "south India",
}
# Kannada labels Wikidata lacks on 2 Dec 2026, built like its other Kannada region labels (direction + ಭಾರತ).
EXTRA_FORMS = {"Q1151567": ["ಪಶ್ಚಿಮ ಭಾರತ"], "Q29024970": ["ಮಧ್ಯ ಭಾರತ"]}
INDIA = "Q668"


def normalise(text: str) -> str:
    text = text.replace("‍", "").replace("–", "-").replace("—", "-").lower()
    return re.sub(r"\s+", " ", re.sub(r"[-‐]", " ", text)).strip()


def fetch_regions(client: Wikimedia | None = None) -> dict[str, dict]:
    """Each region item's surface forms and member entities, from one saved Wikidata response."""
    client = client or Wikimedia(RAW)
    params = {
        "action": "wbgetentities",
        "ids": "|".join(sorted(REGIONS)),
        "props": "labels|aliases|claims",
        "languages": "en|hi|kn",
        "format": "json",
    }
    entities = client.get_json("regions", API, params)["entities"]
    out = {}
    for qid, e in entities.items():
        forms = [v["value"] for v in e.get("labels", {}).values()]
        forms += [a["value"] for v in e.get("aliases", {}).values() for a in v]
        forms += EXTRA_FORMS.get(qid, [])
        members = [
            s["mainsnak"]["datavalue"]["value"]["id"]
            for s in e.get("claims", {}).get("P527", [])
            if s.get("mainsnak", {}).get("snaktype") == "value"
        ]
        out[qid] = {"forms": sorted({normalise(f) for f in forms}), "members": members}
    return out


def find_regions(text: str, regions: dict[str, dict]) -> list[str]:
    """Region items named in the text; the longest form wins where two overlap ("north east india" over "east india")."""
    t = normalise(text)
    forms = sorted(((f, q) for q, r in regions.items() for f in r["forms"]), key=lambda x: -len(x[0]))
    found = []
    for form, qid in forms:
        # "...Indian" counts; "East India Company" is the trading company, not the region. Kannada joins case
        # endings to the word (ಭಾರತದ, ಭಾರತದಲ್ಲಿ), so a Kannada form may run on in Kannada letters.
        tail = r"[\u0c80-\u0cff]*" if re.search(r"[\u0c80-\u0cff]$", form) else r"(?:n)?"
        pattern = rf"(?<!\w){re.escape(form)}{tail}(?!\w)(?! company)"
        if re.search(pattern, t):
            found.append(qid)
            t = re.sub(pattern, " ", t)
    return sorted(set(found))


def century(year: int) -> int:
    return (year - 1) // 100 + 1 if year > 0 else -((-year - 1) // 100 + 1)


def find_centuries(text: str, known: set[int]) -> list[int]:
    """Century numbers named or implied by the text, kept only if the graph has that century node."""
    t = normalise(text)
    out: set[int] = set()
    for a, b in re.findall(r"(\d{1,2})(?:st|nd|rd|th)? (?:to )?(\d{1,2})(?:st|nd|rd|th) centur", t):
        out |= set(range(int(a), int(b) + 1))
    t2 = re.sub(r"(\d{1,2})(?:st|nd|rd|th)? (?:to )?(\d{1,2})(?:st|nd|rd|th) centur", " ", t)
    out |= {int(c) for c in re.findall(r"(\d{1,2})(?:st|nd|rd|th) centur", t2)}
    for a, b in re.findall(r"(?<!\d)(\d{3,4})(?: ?(?:ce|ad))? ?(?:to )?(\d{3,4})(?!\d)", t):
        start, end = int(a), int(b)
        if start < end <= 2100:
            out |= set(range(century(start + 1), century(end) + 1))
    before = re.findall(r"(?:before|pre) ?(\d{3,4})(?!\d)", t)
    before += re.findall(r"(?<!\d)(\d{3,4}) ?(?:ce|ईस्वी|ಸಿಇ)? ?(?:से पहले|ಮೊದಲು|ಕ್ಕಿಂತ ಮೊದಲು)", t)
    for y in before:
        out |= {c for c in known if c <= century(int(y))}
    return sorted(c for c in out if c in known)


def seeds(
    entity_seeds: dict[str, float],
    text: str,
    regions: dict[str, dict],
    nodes: set[str],
    periods: bool = True,
    types: dict[str, set[str]] | None = None,
) -> dict[str, float]:
    """Entity, region, period and (with a type index, decision 0042) type seeds, each group with the same total
    weight; India is never a seed."""
    groups = []
    ents = {q: w for q, w in entity_seeds.items() if q != INDIA and q in nodes}
    if ents:
        total = sum(ents.values())
        groups.append({q: w / total for q, w in ents.items()})
    members = sorted({m for r in find_regions(text, regions) for m in regions[r]["members"] if m in nodes})
    if members:
        groups.append(dict.fromkeys(members, 1 / len(members)))
    if periods:
        known = {int(n.split(":")[1]) for n in nodes if n.startswith("century:")}
        cents = [f"century:{c}" for c in find_centuries(text, known)]
        if cents:
            groups.append(dict.fromkeys(cents, 1 / len(cents)))
    if types is not None:
        named = find_types(text, types)
        if named:
            groups.append(dict.fromkeys(named, 1 / len(named)))
    out: dict[str, float] = {}
    for g in groups:
        for q, w in g.items():
            out[q] = out.get(q, 0.0) + w / len(groups)
    return out


TYPE_LAYER = ROOT / "data/graph/type_v1"
MIN_MEMBERS = 5
CORE_NODES = ROOT / "data/graph/core_v1/nodes.jsonl.gz"


def load_types() -> dict[str, set[str]]:
    """Class names (normalised, English singular and plural) -> class ids, from the type layer (decision 0042).

    A class counts when at least MIN_MEMBERS graph nodes are directly its instances or objects, so abstract
    concepts ("history", "time") that nothing is an instance of drop out. Names are labels in English, Hindi and
    Kannada only: aliases reach the wrong sense ("temple" is an alias of synagogue, "techniques" of means). A class
    already in the core graph takes the core node's labels.
    """
    import gzip
    import json

    members: dict[str, int] = {}
    with gzip.open(TYPE_LAYER / "edges.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            _, r, t, *_ = line.rstrip("\n").split("\t")
            if r in ("P31", "object_type"):
                members[t] = members.get(t, 0) + 1
    classes = {c for c, n in members.items() if n >= MIN_MEMBERS}
    names: dict[str, list[str]] = {}
    for line in gzip.open(TYPE_LAYER / "nodes.jsonl.gz", "rt", encoding="utf-8"):
        n = json.loads(line)
        names[n["id"]] = list(n.get("labels", {}).values())
    for line in gzip.open(CORE_NODES, "rt", encoding="utf-8"):
        n = json.loads(line)
        if n["id"] in classes and n["id"] not in names:
            names[n["id"]] = list(n.get("labels", {}).values())
    index: dict[str, set[str]] = {}
    for qid, ns in names.items():
        if qid not in classes:
            continue
        for name in ns:
            key = normalise(name)
            if len(key) < 4:
                continue
            forms = {key}
            if key.isascii():
                forms |= {key + "s", key[:-1] + "ies"} if key.endswith("y") else {key + "s", key + "es"}
            for k in forms:
                index.setdefault(k, set()).add(qid)
    return index


def find_types(text: str, index: dict[str, set[str]], max_words: int = 3) -> list[str]:
    """Classes named in the text, longest name first, each word used once."""
    words = normalise(text).split()
    taken = [False] * len(words)
    found: set[str] = set()
    for size in range(min(max_words, len(words)), 0, -1):
        for i in range(len(words) - size + 1):
            if any(taken[i : i + size]):
                continue
            key = " ".join(words[i : i + size])
            if key in index:
                found |= index[key]
                taken[i : i + size] = [True] * size
    return sorted(found)
