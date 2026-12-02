"""The type layer: what kind of thing each entity and museum object is (decision 0042).

The core graph says where and when (located in, part of, period) and how things relate (style, dynasty), but not
what a thing is, so a query's subject ("coins", "bronze", "dance") has nothing in the graph to start from. This layer
adds Wikidata classes as nodes:

- entity -> class: each graph entity's truthy "instance of" (P31), read from the raw responses the core graph was
  built from, at the same revision (no new fetch);
- class -> superclass: one step of "subclass of" (P279), so "Hindu temple" also reaches "temple";
- museum object -> class: the object type its museum gives (Cleveland `type`, the Met `objectName`) matched to the
  Wikidata class whose English label or alias is that term (singular or plural). Terms with no such class are
  listed in the report and left out, never guessed.

Class labels and aliases in English, Hindi and Kannada, and the superclass statements, come from one batch of
`wbgetentities` calls; museum terms are looked up with `wbsearchentities`. Raw responses go to data/raw/type_v1/.
The layer is reported apart from the core layer (specification Section 4); the core graph is not changed.

Usage:
    uv run python -m src.graph.type_layer
Output:
    data/graph/type_v1/nodes.jsonl.gz    class nodes not already in the core graph: id, kind "type", labels, names
    data/graph/type_v1/edges.tsv.gz      source, relation (P31, P279 or object_type), target, layer, origin
    results/graph/type_v1.json           counts, unmatched museum terms, input checksums
"""

import gzip
import json
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime

from src.corpus.wikimedia import ROOT, Wikimedia
from src.explorer.build import raw_entities
from src.graph.core_graph import item_values

CORE = ROOT / "data/graph/core_v1"
OUT = ROOT / "data/graph/type_v1"
RAW = ROOT / "data/raw/type_v1"
REPORT = ROOT / "results/graph/type_v1.json"
RECORDS = ROOT / "data/corpus_v1/records.jsonl.gz"
API = "https://www.wikidata.org/w/api.php"
LANGS = ("en", "hi", "kn")
MIN_TERM_OBJECTS = 3  # a museum type term used by fewer objects is not looked up


def museum_terms() -> dict[str, str]:
    """Object document id -> its museum's type term (lower case), from the raw record each document came from."""
    cache: dict[str, object] = {}
    out = {}
    for line in gzip.open(RECORDS, "rt", encoding="utf-8"):
        r = json.loads(line)
        if r["source"] not in ("met", "cleveland"):
            continue
        path, _, frag = r["raw_ref"].partition("#")
        if path not in cache:
            cache[path] = json.load(gzip.open(ROOT / path, "rt", encoding="utf-8"))
        data = cache[path]
        obj = data
        if frag:
            key, val = frag.split("=")
            obj = next((o for o in data.get("data", []) if str(o.get(key)) == val), None)
        if not obj:
            continue
        term = obj.get("type") if r["source"] == "cleveland" else obj.get("objectName")
        # "Dagger (Katar)" is a dagger; the bracket names the local form.
        term = re.sub(r"\s*\([^)]*\)", "", (term or "")).strip().lower()
        if term:
            out[r["id"]] = re.sub(r"\s+", " ", term)
    return out


def singular_plural(term: str) -> set[str]:
    out = {term}
    if term.endswith("ies"):
        out.add(term[:-3] + "y")
    elif term.endswith("ss"):
        out.add(term + "es")
    elif term.endswith("s"):
        out.add(term[:-1])
    else:
        out.add(term + "s")
    return out


def fetch_classes(client: Wikimedia, qids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(qids), 50):
        batch = qids[i : i + 50]
        data = client.get_json(
            "classes",
            API,
            {"action": "wbgetentities", "ids": "|".join(batch), "props": "labels|aliases|claims",
             "languages": "|".join(LANGS), "format": "json"},
        )  # fmt: skip
        for q, e in data.get("entities", {}).items():
            out[q] = {
                "labels": {lang: v["value"] for lang, v in e.get("labels", {}).items()},
                "aliases_en": [a["value"] for a in e.get("aliases", {}).get("en", [])],
                "superclasses": item_values(e.get("claims", {}), "P279"),
            }
    return out


def term_candidates(client: Wikimedia, term: str) -> list[str]:
    """Items among the top 5 search hits named by the term (singular or plural), best first.

    The label must match the term (singular or plural); aliases are not used.
    Whether a candidate is a class at all is checked afterwards (`pick_class`).
    """
    data = client.get_json(
        "search", API,
        {"action": "wbsearchentities", "search": term, "language": "en", "type": "item", "limit": 5, "format": "json"},
    )  # fmt: skip
    forms = singular_plural(term)
    out = []
    for hit in data.get("search", []):
        # Only the label counts: generic words reach the wrong sense through aliases ("relief" -> terrain,
        # "harpoon" -> harmonica, "AX" -> Åland), and a wrong edge in the graph costs more than a missing one.
        if hit.get("label", "").lower() in forms:
            out.append(hit["id"])
    return out


def pick_class(candidates: list[str], info: dict[str, dict]) -> str | None:
    """The first candidate that is a class (has a "subclass of" statement), not a single object or a place."""
    return next((c for c in candidates if info.get(c, {}).get("superclasses")), None)


def main() -> None:
    nodes = {json.loads(line)["id"]: json.loads(line) for line in gzip.open(CORE / "nodes.jsonl.gz", "rt")}
    revisions = {n: d["revision"] for n, d in nodes.items() if d.get("revision") is not None}
    raw = raw_entities(revisions)
    client = Wikimedia(RAW)

    instance: dict[str, list[str]] = {q: item_values(e.get("claims", {}), "P31") for q, e in raw.items()}
    terms = museum_terms()
    term_counts = Counter(terms.values())
    looked_up = sorted(t for t, c in term_counts.items() if c >= MIN_TERM_OBJECTS)
    term_hits = {t: term_candidates(client, t) for t in looked_up}
    hit_info = fetch_classes(client, sorted({c for cs in term_hits.values() for c in cs}))
    term_class = {t: pick_class(cs, hit_info) for t, cs in term_hits.items()}

    classes = sorted({c for cs in instance.values() for c in cs} | {c for c in term_class.values() if c})
    info = hit_info | fetch_classes(client, sorted(set(classes) - set(hit_info)))
    supers = sorted({s for c in classes for s in info.get(c, {}).get("superclasses", [])} - set(classes))
    info |= fetch_classes(client, supers)

    edges = []
    for q, cs in sorted(instance.items()):
        edges += [(q, "P31", c) for c in cs]
    for c in classes:
        edges += [(c, "P279", s) for s in info.get(c, {}).get("superclasses", [])]
    for doc, term in sorted(terms.items()):
        if doc in nodes and term_class.get(term):
            edges.append((doc, "object_type", term_class[term]))

    used = {t for _, _, t in edges} | {s for s, r, _ in edges if r == "P279"}
    new_nodes = sorted(used - set(nodes))
    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT / "nodes.jsonl.gz", "wt", encoding="utf-8") as f:
        for c in new_nodes:
            i = info.get(c, {})
            names = defaultdict(list)
            for lang, label in i.get("labels", {}).items():
                names[lang].append(label)
            names["en"] += i.get("aliases_en", [])
            f.write(json.dumps({"id": c, "kind": "type", "labels": i.get("labels", {}), "names": dict(names)},
                               ensure_ascii=False) + "\n")  # fmt: skip
    with gzip.open(OUT / "edges.tsv.gz", "wt", encoding="utf-8") as f:
        f.write("source\trelation\ttarget\tlayer\torigin\n")
        for s, r, t in edges:
            f.write(f"{s}\t{r}\t{t}\ttype\t{'museum' if r == 'object_type' else 'wikidata'}\n")

    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "entities_with_a_class": sum(bool(c) for c in instance.values()),
        "entities": len(instance),
        "classes": len(classes),
        "superclasses_added": len(supers),
        "new_nodes": len(new_nodes),
        "edges_by_relation": dict(Counter(r for _, r, _ in edges)),
        "museum_objects_typed": sum(1 for d, t in terms.items() if d in nodes and term_class.get(t)),
        "museum_objects": sum(1 for d in terms if d in nodes),
        "museum_terms_matched": {t: c for t, c in sorted(term_class.items()) if c},
        "museum_terms_unmatched": sorted(t for t, c in term_class.items() if not c),
        "wikidata_calls": {"fetched": client.fetched, "reused": client.reused},
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("museum_terms")}, indent=1))


if __name__ == "__main__":
    main()
