"""Hand overrides of single Wikidata values (docs/data_notes.md section 10, decided by the author on 2 Dec 2026).

`data/seeds/curated/entity_overrides_v1.csv` names, for each override, where the value comes from, never the value
itself: the values are read from the raw responses saved in `data/raw/overrides_v1/` (Wikidata and the English
Wikipedia, fetched on 2 Dec 2026 with `fetch()`). Sources:
    enwiki                               the English Wikipedia article's primary coordinate
    wikidata_latitude+enwiki_longitude   Wikidata's latitude with the article's longitude
    none                                 no value: the coordinate or label is dropped
The explorer reads coordinates through `coordinates()`; the query linker reads dropped labels through `dropped_labels()`.
"""

import csv
import json

from src.corpus.wikimedia import ROOT, Wikimedia

TABLE = ROOT / "data/seeds/curated/entity_overrides_v1.csv"
RAW = ROOT / "data/raw/overrides_v1"
WIKIDATA = "https://www.wikidata.org/w/api.php"


def rows() -> list[dict]:
    return list(csv.DictReader(TABLE.open(encoding="utf-8"))) if TABLE.exists() else []


def fetch(client: Wikimedia | None = None) -> tuple[dict, dict]:
    """The Wikidata entities and English Wikipedia coordinates behind the overrides (cached in RAW)."""
    client = client or Wikimedia(RAW)
    qids = sorted({r["qid"] for r in rows()})
    entities = client.get_json(
        "wikidata_entities",
        WIKIDATA,
        {
            "action": "wbgetentities",
            "ids": "|".join(qids),
            "props": "labels|descriptions|claims|sitelinks|info",
            "languages": "en|kn|hi|ta",
            "format": "json",
        },
    )["entities"]
    titles = [entities[q]["sitelinks"]["enwiki"]["title"] for q in qids if "enwiki" in entities[q].get("sitelinks", {})]
    pages = client.wiki(
        "enwiki_coordinates",
        {
            "action": "query",
            "prop": "coordinates|revisions",
            "rvprop": "ids",
            "titles": "|".join(titles),
            "coprimary": "all",
        },
    )["query"]["pages"]
    by_title = {p["title"]: p for p in pages}
    articles = {
        q: by_title.get(entities[q]["sitelinks"]["enwiki"]["title"])
        for q in qids
        if "enwiki" in entities[q].get("sitelinks", {})
    }
    return entities, articles


def coordinates(client: Wikimedia | None = None) -> dict[str, tuple[float, float] | None]:
    """Entity -> the overriding (lat, lon), or None where the coordinate is dropped."""
    wanted = [r for r in rows() if r["field"] == "coordinate"]
    if not wanted:
        return {}
    entities, articles = fetch(client)
    out: dict[str, tuple[float, float] | None] = {}
    for r in wanted:
        q, source = r["qid"], r["source"]
        if source == "none":
            out[q] = None
            continue
        article = (articles.get(q) or {}).get("coordinates", [{}])[0]
        if source == "enwiki":
            out[q] = (float(article["lat"]), float(article["lon"]))
        elif source == "wikidata_latitude+enwiki_longitude":
            claim = entities[q]["claims"]["P625"][0]["mainsnak"]["datavalue"]["value"]
            out[q] = (float(claim["latitude"]), float(article["lon"]))
        else:
            raise SystemExit(f"{TABLE.name}: unknown source {source!r} for {q}")
    return out


def dropped_labels() -> dict[str, set[str]]:
    """Entity -> the languages whose label (and the same name among its aliases) is dropped."""
    out: dict[str, set[str]] = {}
    for r in rows():
        if r["field"].startswith("label_") and r["source"] == "none":
            out.setdefault(r["qid"], set()).add(r["field"].removeprefix("label_"))
    return out


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in coordinates().items()}, indent=2))
    print({k: sorted(v) for k, v in dropped_labels().items()})
