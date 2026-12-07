"""Path repair: give entities back the "located in" (P131) edge the core graph lost, from Wikidata facts (0047).

The core graph keeps a statement target only when two or more corpus entities point to it (decision 0020), so a site
located in its own village loses its only P131 edge, and PageRank from the district never reaches it. This module walks
each lost target's own P131 chain upward until it meets a node of the graph, and adds one edge from the entity to that
node. These are Wikidata facts, not predictions; the layer is post hoc and exploratory, kept apart from the core.

It also measures reach before any retrieval run: how many relevant dev documents a layer newly brings within two steps
of their query's seeds. Completion can only help retrieval where its edges lie on the paths queries take.

Usage:
    uv run python -m src.graph.path_repair layer     # fetch the lost targets' chains, write the layer
    uv run python -m src.graph.path_repair reach --layers repaired_p131 predicted_rules_c05

Output:
    data/raw/path_repair_v1/                    raw wbgetentities responses for the lost targets and their parents
    data/graph/repaired_p131_v1/edges.tsv.gz    source, relation, target, layer, origin, revision
    results/graph/path_repair_v1.json           counts, and reach on dev for each layer asked
"""

import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime

from src.corpus.wikimedia import ROOT, Wikimedia
from src.graph.core_graph import fetch_entities, item_values
from src.graph.link_prediction import commit

RAW_CORE = ROOT / "data/raw/graph_core_v1"
RAW_DIR = ROOT / "data/raw/path_repair_v1"
NODES = ROOT / "data/graph/core_v1/nodes.jsonl.gz"
EDGES = ROOT / "data/graph/core_v1/edges.tsv.gz"
LAYER = "repaired_p131"
REPORT = ROOT / "results/graph/path_repair_v1.json"
MAX_STEPS = 4  # village -> block -> district -> state is the longest chain expected
SKIP = ("about", "in_period")  # documents and centuries: every relevant document is one "about" step from its entity


def cached_entities() -> dict[str, dict]:
    """Entity JSON saved when the core graph was built: the snapshot the graph's edges come from."""
    out = {}
    for path in sorted(RAW_CORE.glob("*.json.gz")):
        data = json.loads(gzip.open(path, "rt", encoding="utf-8").read())
        data = data.get("body", data)
        for ent in data.get("entities", {}).values():
            if "missing" not in ent:
                out[ent["id"]] = ent
    return out


def graph() -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    types = {}
    for line in gzip.open(NODES, "rt", encoding="utf-8"):
        n = json.loads(line)
        types[n["id"]] = "document" if n["kind"] == "document" else n["type"]
    with gzip.open(EDGES, "rt", encoding="utf-8") as f:
        edges = [(e["source"], e["relation"], e["target"]) for e in csv.DictReader(f, delimiter="\t")]
    return types, edges


def lost(entities: dict[str, dict], types: dict[str, str], edges) -> dict[str, list[str]]:
    """Entities with no P131 edge in the graph whose Wikidata P131 values all point outside it."""
    has = {s for s, r, _ in edges if r == "P131"}
    out = {}
    for q, t in types.items():
        if t == "document" or q in has or q not in entities:
            continue
        values = item_values(entities[q].get("claims", {}), "P131")
        if values and not any(v in types for v in values):
            out[q] = values
    return out


def climb(start: list[str], parents: dict[str, list[str]], known: set[str]) -> tuple[str, int] | None:
    """The first graph node on the P131 chain above `start` (breadth first), and the number of steps to it."""
    frontier, seen = list(start), set(start)
    for step in range(1, MAX_STEPS + 1):
        hits = sorted(v for v in frontier if v in known)
        if hits:
            return hits[0], step
        nxt = []
        for v in frontier:
            for p in parents.get(v, []):
                if p not in seen:
                    seen.add(p)
                    nxt.append(p)
        frontier = nxt
    return None


def layer() -> None:
    entities = cached_entities()
    types, edges = graph()
    missing = lost(entities, types, edges)
    wm = Wikimedia(RAW_DIR)
    parents: dict[str, list[str]] = {}
    revisions: dict[str, str] = {}
    frontier = sorted({v for vs in missing.values() for v in vs})
    for level in range(MAX_STEPS):
        ask = [q for q in frontier if q not in parents and q not in types]
        if not ask:
            break
        fetched, redirects, _ = fetch_entities(wm, ask, f"level{level}")
        for q in ask:
            ent = fetched.get(redirects.get(q, q))
            parents[q] = [redirects.get(v, v) for v in item_values(ent.get("claims", {}), "P131")] if ent else []
            revisions[q] = str(ent.get("lastrevid", "")) if ent else ""
        frontier = sorted({p for q in ask for p in parents[q]})
    rows, steps, reached_types = [], Counter(), Counter()
    for q, values in sorted(missing.items()):
        hit = climb(values, parents, set(types))
        if hit and hit[0] != q:
            target, n = hit
            rows.append((q, "P131", target, ";".join(revisions.get(v, "") for v in values)))
            steps[n] += 1
            reached_types[types[target]] += 1
    out = ROOT / f"data/graph/{LAYER}_v1"
    out.mkdir(parents=True, exist_ok=True)
    with gzip.open(out / "edges.tsv.gz", "wt", encoding="utf-8") as f:
        f.write("source\trelation\ttarget\tlayer\torigin\trevision\n")
        for s, r, t, rev in rows:
            f.write(f"{s}\t{r}\t{t}\trepaired\twikidata_chain\t{rev}\n")
    report = load_report()
    report.update(
        {
            "generated": datetime.now(UTC).isoformat(timespec="seconds"),
            "commit": commit(),
            "decision": "0047",
            "exploratory": True,
            "entities_without_p131_edge": sum(
                1 for q, t in types.items() if t != "document" and q not in {s for s, r, _ in edges if r == "P131"}
            ),
            "lost_to_the_connector_rule": len(missing),
            "lost_by_type": dict(Counter(types[q] for q in missing).most_common()),
            "targets_fetched": len(parents),
            "repaired": len(rows),
            "repaired_steps_up": dict(sorted(steps.items())),
            "repaired_target_types": dict(reached_types.most_common()),
            "note": "Chains fetched from live Wikidata on the generated date; the entities' own claims are the "
            "snapshot's (data/raw/graph_core_v1).",
        }
    )
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("lost_to_the_connector_rule", "repaired", "repaired_steps_up")}))


def load_report() -> dict:
    return json.loads(REPORT.read_text()) if REPORT.exists() else {}


def neighbours(paths) -> dict[str, set[str]]:
    nb: dict[str, set[str]] = defaultdict(set)
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for e in csv.DictReader(f, delimiter="\t"):
                if e["relation"] not in SKIP:
                    nb[e["source"]].add(e["target"])
                    nb[e["target"]].add(e["source"])
    return nb


def within_two(doc_entities: set[str], seeds: set[str], nb: dict[str, set[str]]) -> bool:
    """Seed -> neighbour -> entity of the document (or closer): the paths PageRank mostly follows."""
    near = set(seeds).union(*(nb[s] for s in seeds)) if seeds else set()
    return bool(doc_entities & near) or any(nb[e] & near for e in doc_entities)


def read_seeds(path) -> dict[str, set[str]]:
    out = {}
    for line in open(path, encoding="utf-8"):
        q, s = line.rstrip("\n").split("\t")
        out[q] = {x.rsplit(":", 1)[0] for x in s.split(";") if x and not x.startswith("century")}
    return out


def reach(layers: list[str], split: str = "dev") -> None:
    """Relevant (grade 2+) documents within two steps of their query's seeds, core alone and core plus each layer."""
    about: dict[str, set[str]] = defaultdict(set)
    with gzip.open(EDGES, "rt", encoding="utf-8") as f:
        for e in csv.DictReader(f, delimiter="\t"):
            if e["relation"] == "about":
                about[e["source"]].add(e["target"])
    seeds = read_seeds(ROOT / f"data/queries/{split}_v1_rp_seeds.tsv")
    relevant: dict[str, set[str]] = defaultdict(set)
    for line in open(ROOT / f"data/qrels/{split}_kge_v1.qrels", encoding="utf-8"):
        q, _, d, g = line.split()
        if int(g) >= 2 and q in seeds:
            relevant[q].add(d)
    core = neighbours([EDGES])
    base = {(q, d) for q, ds in relevant.items() for d in ds if within_two(about[d], seeds[q], core)}
    out = {"split": split, "relevant": sum(map(len, relevant.values())), "within_two_core": len(base), "layers": {}}
    for name in layers:
        nb = neighbours([EDGES, ROOT / f"data/graph/{name}_v1/edges.tsv.gz"])
        new = {
            (q, d)
            for q, ds in relevant.items()
            for d in ds
            if (q, d) not in base and within_two(about[d], seeds[q], nb)
        }
        out["layers"][name] = {"newly_within_two": len(new), "queries_touched": len({q for q, _ in new})}
    report = load_report()
    report.setdefault("reach", {})[split] = out
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(out))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("layer", "reach"))
    p.add_argument("--layers", nargs="*", default=[LAYER])
    p.add_argument("--split", default="dev", choices=("dev",))  # reach guides the dev choice; test is never looked at
    a = p.parse_args()
    if a.step == "layer":
        layer()
    else:
        reach(a.layers, a.split)


if __name__ == "__main__":
    main()
