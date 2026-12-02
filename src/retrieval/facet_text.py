"""Facet text: each document's graph facts written as text and prefixed to its passages (decision 0044, W7).

The same facts PageRank uses as structure (decision 0039, 0042) are given to the dense model as text, so the two
uses can be compared on the same queries and judgements:

    Region: Karnataka. Period: 12th century, 13th century. Type: Hindu temple.

- Region: the states and union territories the document's entities lie in, found by following "located in"
  (P131), "part of" (P361) and "location" (P276) up to MAX_HOPS steps from the entities the document is about.
  States are the members of the six region items (decision 0039), so the list is Wikidata's.
- Period: the century nodes the document is joined to (`in_period`).
- Type: the classes of the type layer (decision 0042) for the document (museum object type) or for the entities it
  is about (instance of), at most MAX_TYPES, most specific first (fewest members).

Only English is written; no other text changes. The passage ids stay the same.

Usage:
    uv run python -m src.retrieval.facet_text
Output:
    data/passages/passages_facets_v1.jsonl.gz, data/passages/manifest_facets_v1.json
"""

import gzip
import hashlib
import json
from collections import Counter, defaultdict, deque
from datetime import UTC, datetime

from src.corpus.wikimedia import ROOT
from src.graph_retrieval import region_period

CORE = ROOT / "data/graph/core_v1"
TYPES = ROOT / "data/graph/type_v1"
PASSAGES = ROOT / "data/passages/passages_v1.jsonl.gz"
OUT = ROOT / "data/passages/passages_facets_v1.jsonl.gz"
MANIFEST = ROOT / "data/passages/manifest_facets_v1.json"
MAX_HOPS = 4
MAX_TYPES = 2
UP = {"P131", "P361", "P276"}


def ordinal(n: int) -> str:
    """12 -> "12th century"; -3 -> "3rd century BCE" (century nodes number BCE centuries as negatives)."""
    return f"{-n}{suffix(-n)} century BCE" if n < 0 else f"{n}{suffix(n)} century"


def suffix(n: int) -> str:
    return "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def facets() -> dict[str, str]:
    labels = {}
    for path in (CORE / "nodes.jsonl.gz", TYPES / "nodes.jsonl.gz"):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            n = json.loads(line)
            labels.setdefault(n["id"], n.get("labels", {}).get("en", ""))
    up: dict[str, set[str]] = defaultdict(set)
    about: dict[str, list[str]] = defaultdict(list)
    periods: dict[str, list[int]] = defaultdict(list)
    with gzip.open(CORE / "edges.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            s, r, t, *_ = line.rstrip("\n").split("\t")
            if r in UP:
                up[s].add(t)
            elif r == "about":
                about[s].append(t)
            elif r == "in_period":
                periods[s].append(int(t.split(":")[1]))
    klass: dict[str, list[str]] = defaultdict(list)
    members = Counter()
    with gzip.open(TYPES / "edges.tsv.gz", "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            s, r, t, *_ = line.rstrip("\n").split("\t")
            if r in ("P31", "object_type"):
                klass[s].append(t)
                members[t] += 1
    regions = region_period.fetch_regions()
    states = {m for r in regions.values() for m in r["members"]}

    def states_of(entity: str) -> set[str]:
        seen, found, queue = {entity}, set(), deque([(entity, 0)])
        while queue:
            node, depth = queue.popleft()
            if node in states:
                found.add(node)
                continue
            if depth < MAX_HOPS:
                for nxt in sorted(up.get(node, ())):
                    if nxt not in seen:
                        seen.add(nxt)
                        queue.append((nxt, depth + 1))
        return found

    docs = set(about) | set(periods) | {s for s in klass if ":" in s}
    out = {}
    for doc in sorted(docs):
        ents = about.get(doc, [])
        region = sorted({labels.get(s, "") for e in ents for s in states_of(e)} - {""})
        # A Wikipedia article has no period edge of its own; it takes the periods of the entities it is about.
        cents = sorted(set(periods.get(doc, [])) | {c for e in ents for c in periods.get(e, [])})
        # A museum object's own type wins; the entity it is linked to is often a place, whose class is not the
        # object's ("sovereign state" for a sunbonnet linked to India).
        kinds = klass.get(doc) or [c for e in ents for c in klass.get(e, [])]
        kinds = sorted(dict.fromkeys(k for k in kinds if labels.get(k)), key=lambda k: (members[k], k))[:MAX_TYPES]
        parts = []
        if region:
            parts.append("Region: " + ", ".join(region) + ".")
        if cents:
            parts.append("Period: " + ", ".join(ordinal(c) for c in cents) + ".")
        if kinds:
            parts.append("Type: " + ", ".join(labels[k] for k in kinds) + ".")
        if parts:
            out[doc] = " ".join(parts)
    return out


def main() -> None:
    text = facets()
    n_prefixed = n_all = 0
    with gzip.open(PASSAGES, "rt", encoding="utf-8") as src, gzip.open(OUT, "wt", encoding="utf-8") as dst:
        for line in src:
            p = json.loads(line)
            n_all += 1
            prefix = text.get(p["doc_id"])
            if prefix:
                p["contents"] = f"{prefix} {p['contents']}"
                n_prefixed += 1
            dst.write(json.dumps(p, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(OUT.read_bytes()).hexdigest()
    manifest = {
        "built": datetime.now(UTC).date().isoformat(),
        "from": {"path": str(PASSAGES.relative_to(ROOT)), "sha256": hashlib.sha256(PASSAGES.read_bytes()).hexdigest()},
        "passages": {"path": str(OUT.relative_to(ROOT)), "sha256": sha, "bytes": OUT.stat().st_size},
        "passage_count": n_all,
        "passages_prefixed": n_prefixed,
        "documents_with_facets": len(text),
        "examples": dict(list(text.items())[:5]),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"{OUT.relative_to(ROOT)}: {n_prefixed} of {n_all} passages prefixed; {len(text)} documents with facets")


if __name__ == "__main__":
    main()
