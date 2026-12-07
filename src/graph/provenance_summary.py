"""A short, readable provenance summary of one entity: at most five plain lines a reviewer can read instead of a
change log (decision 0049).

    1 sources      the Wikidata item (revision, saved response, retrieval time) and the corpus records about it
    2 facts        statement edges out (statements, relations) and in (from how many entities); period edges
    3 flags        the integrity constraints that flagged it (decision 0043)
    4 repairs      what the author's review did to it, with the reason
    5 last change  the item's last modification at retrieval, and the graph build

The evaluation takes the 20 entities with the most edges: each summary must account for every edge that touches the
entity (checked by counting the edges each line names against the edge list) and stay within five lines; the
compression is edges per summary line.

Usage:
    uv run python -m src.graph.provenance_summary [--entity Q3536222]
Outputs:
    results/graph/provenance_summaries_v1.md and .json
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime

from src.corpus.wikimedia import ROOT
from src.graph.provenance import BUILD, CONSTRAINTS, SHEET, read_provenance, saved_entities

OUT = ROOT / "results/graph/provenance_summaries_v1"
TOP = 20
MAX_LINES = 5


class Index:
    def __init__(self, rows: list[dict], entities: dict, violations: list[dict], sheet: list[dict], build: dict):
        self.out, self.inc = defaultdict(list), defaultdict(list)
        for p in rows:
            self.out[p["source"]].append(p)
            self.inc[p["target"]].append(p)
        self.entities, self.build = entities, build
        self.flags = defaultdict(list)
        for v in violations:
            for q in v["entities"]:
                self.flags[q].append(v)
        self.reviews = defaultdict(list)
        for r in sheet:
            for q in r["entities"].split():
                self.reviews[q].append(r)

    def incident(self, q: str) -> int:
        return len(self.out[q]) + len(self.inc[q])


def summarise(ix: Index, q: str) -> dict:
    """The lines, and the edge counts each line accounts for."""
    out, inc, e = ix.out[q], ix.inc[q], ix.entities.get(q, {})
    about = [p for p in inc if p["origin"] == "corpus"]
    stmt_out = [p for p in out if p["origin"] == "wikidata"]
    stmt_in = [p for p in inc if p["origin"] == "wikidata"]
    period = [p for p in out if p["relation"] == "in_period"]
    other = len(out) + len(inc) - len(about) - len(stmt_out) - len(stmt_in) - len(period)
    sources = Counter((p.get("record") or {}).get("source", "") for p in about)
    lines = [
        f"Sources: Wikidata item {q} (revision {e.get('revision', '?')}, saved in {e.get('file', '?')}, retrieved "
        f"{e.get('retrieved', '?')[:10]}); {len(about)} corpus records are about it"
        + (f" ({', '.join(f'{s} {n}' for s, n in sources.most_common())})" if sources else "")
        + ".",
        f"Facts: {len(stmt_out)} statement edges out, from {len({s for p in stmt_out for s in p['statements']})} "
        f"statements ({', '.join(f'{r} {n}' for r, n in Counter(p['relation'] for p in stmt_out).most_common(4)) or 'none'}); "
        f"{len(stmt_in)} statement edges in, from {len({p['source'] for p in stmt_in})} entities; "
        f"{len(period)} period edges derived from its own date statements.",
    ]
    flags = Counter(v["constraint"] for v in ix.flags[q])
    lines.append(
        "Flags: "
        + (
            ", ".join(f"{c} x{n}" for c, n in sorted(flags.items())) + " (decision 0043)."
            if flags
            else "no integrity constraint flagged it."
        )
    )
    reviews = ix.reviews[q]
    dropped = [p for p in out if "repair" in p]
    if reviews:
        parts = [f"{r['id']} {r['constraint']} {r['decision']}: {r['reason'].rstrip('.')}" for r in reviews[:2]]
        more = f"; {len(reviews) - 2} more rows" if len(reviews) > 2 else ""
        lines.append(
            f"Repairs: reviewed on the budget sheet ({'; '.join(parts)}{more})"
            + (f"; {len(dropped)} of its edges dropped." if dropped else ".")
        )
    else:
        lines.append("Repairs: none.")
    lines.append(
        f"Last change: modified on Wikidata {e.get('modified', '?')[:10]} (at retrieval); graph built "
        f"{ix.build.get('date', '?')} at commit {ix.build.get('commit', '?')[:7]}."
    )
    counts = {
        "about": len(about),
        "statements_out": len(stmt_out),
        "statements_in": len(stmt_in),
        "period": len(period),
        "other": other,
    }
    return {"entity": q, "lines": lines, "counts": counts}


def evaluate(ix: Index, summaries: list[dict]) -> dict:
    rows = []
    for s in summaries:
        edges = ix.incident(s["entity"])
        named = sum(v for k, v in s["counts"].items() if k != "other")
        rows.append({"entity": s["entity"], "edges": edges, "accounted": named, "lines": len(s["lines"]),
                     "complete": named == edges, "within_limit": len(s["lines"]) <= MAX_LINES,
                     "edges_per_line": round(edges / len(s["lines"]), 1)})  # fmt: skip
    return {
        "entities": len(rows),
        "complete": sum(r["complete"] for r in rows),
        "within_limit": sum(r["within_limit"] for r in rows),
        "edges": sum(r["edges"] for r in rows),
        "lines": sum(r["lines"] for r in rows),
        "edges_per_line": round(sum(r["edges"] for r in rows) / sum(r["lines"] for r in rows), 1),
        "rows": rows,
    }


def load() -> Index:
    rows = read_provenance()
    violations = json.loads(CONSTRAINTS.read_text())["violations"]
    sheet = list(csv.DictReader(SHEET.open(encoding="utf-8")))
    return Index(rows, saved_entities(), violations, sheet, json.loads(BUILD.read_text()))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--entity")
    a = p.parse_args()
    ix = load()
    if a.entity:
        print("\n".join(summarise(ix, a.entity)["lines"]))
        return
    qids = [q for q in set(ix.out) | set(ix.inc) if q.startswith("Q")]
    top = sorted(qids, key=lambda q: (-ix.incident(q), q))[:TOP]
    summaries = [summarise(ix, q) for q in top]
    ev = evaluate(ix, summaries)
    payload = {"generated": datetime.now(UTC).isoformat(timespec="seconds"), "decision": "0049", "evaluation": ev,
               "summaries": summaries}  # fmt: skip
    OUT.with_suffix(".json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    lines = [
        "# Provenance summaries of the 20 most-linked entities",
        "",
        f"Generated {payload['generated'][:10]} by `src/graph/provenance_summary.py` from "
        "`data/graph/core_v1/provenance.jsonl.gz` (decision 0049); do not edit by hand.",
        "",
        f"Every summary is checked against the edge list: {ev['complete']} of {ev['entities']} account for all the edges "
        f"that touch the entity, and {ev['within_limit']} of {ev['entities']} stay within {MAX_LINES} lines. Together "
        f"they cover {ev['edges']} edges in {ev['lines']} lines, {ev['edges_per_line']} edges per line.",
        "",
        "| Entity | Edges | Accounted for | Lines | Edges per line |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [
        f"| {r['entity']} | {r['edges']} | {r['accounted']} | {r['lines']} | {r['edges_per_line']} |"
        for r in ev["rows"]
    ]
    for s in summaries:
        lines += ["", f"## {s['entity']}", ""] + [f"- {x}" for x in s["lines"]]
    OUT.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print(
        f"wrote {OUT.with_suffix('.md')}: complete {ev['complete']}/{ev['entities']}, within limit {ev['within_limit']}"
    )


if __name__ == "__main__":
    main()
