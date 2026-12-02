"""Integrity constraints over the knowledge graph and gazetteer, with repairs (decision 0043, workstream W6).

Errors are found without reading any query, so their effect on retrieval can be measured fairly:

    C1  a place whose country is India has a point outside India's box (the explorer's box)
    C2  a name is one entity's alias and another entity's main label, in the same language
    C3  two entities share a main label in the same language
    C4  a person's birth date is later than their death date
    C5  an India entity is "located in" (P131) an entity whose country is not India

Repairs:
    automatic  C2: the alias stops linking (the name keeps linking to the entity whose label it is); C1: the point
               is not drawn. Both are stated rules, applied the same way to every violation.
    budgeted   C3, C4, C5: ranked by how many documents the entities involved are about, the top BUDGET go to the
               author on a sheet (`decision`: keep, repair or drop, with a reason). Wikidata is not edited.

Usage:
    uv run python -m src.graph.constraints            violations, automatic repairs, the budget sheet
Output:
    results/graph/constraints_v1.json                 counts per constraint, every violation
    data/graph/repairs_v1.jsonl                       one automatic repair per line (constraint, entity, action)
    data/graph/repair_sheet_v1.csv                    the budgeted violations for the author
"""

import csv
import gzip
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime

from src.corpus.wikimedia import ROOT
from src.explorer.build import INDIA_BOX, raw_entities
from src.graph.core_graph import item_values

CORE = ROOT / "data/graph/core_v1"
GAZETTEER = ROOT / "data/gazetteer/gazetteer_v1.jsonl.gz"
REPORT = ROOT / "results/graph/constraints_v1.json"
REPAIRS = ROOT / "data/graph/repairs_v1.jsonl"
SHEET = ROOT / "data/graph/repair_sheet_v1.csv"
BUDGET = 50
INDIA = "Q668"
LANGS = ("en", "hi", "kn")


def inside_india(lat: float, lon: float) -> bool:
    return INDIA_BOX["lat"][0] <= lat <= INDIA_BOX["lat"][1] and INDIA_BOX["lon"][0] <= lon <= INDIA_BOX["lon"][1]


def year(claims: dict, prop: str) -> int | None:
    for s in claims.get(prop, []):
        v = s.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and "time" in v:
            try:
                return int(v["time"].split("-")[0].lstrip("+") or 0) * (-1 if v["time"].startswith("-") else 1)
            except ValueError:
                continue
    return None


def check_entities(raw: dict[str, dict]) -> list[dict]:
    """C1, C4 and C5 from the raw responses the core graph was built from."""
    out = []
    for q, e in sorted(raw.items()):
        claims = e.get("claims", {})
        indian = INDIA in item_values(claims, "P17")
        if indian:
            for s in claims.get("P625", []):
                v = s.get("mainsnak", {}).get("datavalue", {}).get("value")
                if v and str(v.get("globe", "")).endswith("Q2") and not inside_india(v["latitude"], v["longitude"]):
                    out.append({"constraint": "C1", "entities": [q], "detail": f"{v['latitude']},{v['longitude']}"})
                    break
        born, died = year(claims, "P569"), year(claims, "P570")
        if born is not None and died is not None and abs(born) > 0 and born > died:
            out.append({"constraint": "C4", "entities": [q], "detail": f"born {born}, died {died}"})
        if indian:
            for target in item_values(claims, "P131"):
                countries = item_values((raw.get(target) or {}).get("claims", {}), "P17")
                if countries and INDIA not in countries:
                    out.append({"constraint": "C5", "entities": [q, target], "detail": f"P131 {target}: {countries}"})
    return out


def check_names(gazetteer: list[dict]) -> list[dict]:
    """C2 and C3 from the gazetteer's labels and names."""
    labels: dict[tuple[str, str], set[str]] = defaultdict(set)
    aliases: dict[tuple[str, str], set[str]] = defaultdict(set)
    for e in gazetteer:
        for lang in LANGS:
            main = e.get("label", {}).get(lang)
            if main:
                labels[(lang, main.casefold())].add(e["qid"])
            for n in e.get("names", {}).get(lang, []):
                if n != main:
                    aliases[(lang, n.casefold())].add(e["qid"])
    out = []
    for key, holders in sorted(aliases.items()):
        others = holders - labels.get(key, set())
        if key in labels and others:
            out.append(
                {"constraint": "C2", "entities": sorted(others), "label_of": sorted(labels[key]),
                 "language": key[0], "name": key[1]}
            )  # fmt: skip
    for key, holders in sorted(labels.items()):
        if len(holders) > 1:
            out.append({"constraint": "C3", "entities": sorted(holders), "language": key[0], "name": key[1]})
    return out


def documents_about() -> Counter:
    about = Counter()
    with gzip.open(CORE / "edges.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            _, r, t, *_ = line.rstrip("\n").split("\t")
            if r == "about":
                about[t] += 1
    return about


def main() -> None:
    nodes = {json.loads(line)["id"]: json.loads(line) for line in gzip.open(CORE / "nodes.jsonl.gz", "rt")}
    revisions = {n: d["revision"] for n, d in nodes.items() if d.get("revision") is not None}
    gazetteer = [json.loads(line) for line in gzip.open(GAZETTEER, "rt", encoding="utf-8")]
    violations = check_entities(raw_entities(revisions)) + check_names(gazetteer)
    about = documents_about()
    for v in violations:
        v["documents"] = sum(about[q] for q in v["entities"] + v.get("label_of", []))

    automatic = []
    for v in violations:
        if v["constraint"] == "C2":
            automatic += [{"constraint": "C2", "entity": q, "action": "unlink_alias", "language": v["language"],
                           "name": v["name"], "label_of": v["label_of"]} for q in v["entities"]]  # fmt: skip
        elif v["constraint"] == "C1":
            automatic.append({"constraint": "C1", "entity": v["entities"][0], "action": "no_point"})
    REPAIRS.parent.mkdir(parents=True, exist_ok=True)
    with open(REPAIRS, "w", encoding="utf-8") as f:
        for r in automatic:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    budgeted = sorted(
        (v for v in violations if v["constraint"] in ("C3", "C4", "C5")),
        key=lambda v: (-v["documents"], v["constraint"], v["entities"]),
    )[:BUDGET]
    labels = {e["qid"]: e.get("label", {}).get("en", "") for e in gazetteer}
    if SHEET.exists() and any(r.get("decision", "").strip() for r in csv.DictReader(SHEET.open(encoding="utf-8"))):
        raise SystemExit(f"{SHEET.name} already has the author's decisions; it is never rewritten")
    with open(SHEET, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "constraint", "language", "name", "entities", "english_labels", "documents", "detail",
                    "decision", "keep_for", "reason"])  # fmt: skip
        for i, v in enumerate(budgeted, 1):
            w.writerow([f"r{i:03d}", v["constraint"], v.get("language", ""), v.get("name", ""),
                        " ".join(v["entities"]), " | ".join(labels.get(q, "") for q in v["entities"]),
                        v["documents"], v.get("detail", ""), "", "", ""])  # fmt: skip

    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "violations_by_constraint": dict(sorted(Counter(v["constraint"] for v in violations).items())),
        "automatic_repairs": dict(Counter(r["action"] for r in automatic)),
        "budget": BUDGET,
        "budgeted": len(budgeted),
        "violations": violations,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "violations"}, indent=1))


if __name__ == "__main__":
    main()
