"""The sparse-tier top-up of the benchmark (decision 0031, step 3, as changed on 29 Nov 2026).

The 200 benchmark queries hold no sparse-tier target (`results/queries/split_v1.md`), and no coverage-audit entry
is both sparse and in the corpus, so the top-up draws its topics from the corpus's own sparse-tier entities. An
entity is eligible when a corpus document is about it (so its queries can be judged), the gazetteer gives it an
English label and one of the heritage types below, and its provisional coverage tier is sparse. The draw is seeded
and uses the tier alone: nothing about any system's results enters it.

Each slot gets one entity per rank (rank 0 and two reserves, as in the benchmark grid), a searcher (role and
purpose) dealt from the same grid, a query type and a language. The split is fixed here, slot by slot, so the 200
benchmark queries keep their split and no dev query can move into test (0031 note of 29 Nov).

Usage:
    uv run python -m src.queries.topup
Outputs:
    data/queries/topup_cells_v1.jsonl     one cell per slot and rank, read by notebooks/query_generation.ipynb
    results/queries/topup_cells_v1.json   eligible entities per type, the draw, the slots
"""

import gzip
import json
import random
from collections import Counter

from src.corpus.wikimedia import ROOT
from src.queries.grid import ROLES, cycle
from src.queries.prompts import ENTITY_TYPES
from src.queries.tiers import build, document_entities, fetch, saved_statements

GAZETTEER = ROOT / "data/gazetteer/gazetteer_v1.jsonl.gz"
CELLS = ROOT / "data/queries/topup_cells_v1.jsonl"
REPORT = ROOT / "results/queries/topup_cells_v1.json"
SEED = 20261129
RESERVES = 2
# Decision 0031: at least 8 sparse dev and 30 sparse test queries. Languages in the benchmark's proportions
# (four fifths English, a tenth each Hindi and Kannada).
SLOTS = {"dev": {"en": 6, "hi": 1, "kn": 1}, "test": {"en": 24, "hi": 3, "kn": 3}}
# A concept query names no specific entity (prompts.QUERY_TYPES), so it cannot be about one; the other three can.
TYPES = ["simple", "entity", "complex"]


def eligible() -> list[dict]:
    tiers, wm = build()
    statements = saved_statements()
    docs = set(document_entities())
    gaz = {}
    with gzip.open(GAZETTEER, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["qid"] in docs and r["type"] in ENTITY_TYPES and r["label"].get("en"):
                gaz[r["qid"]] = r
    # The same call as tiers.build(), so its saved responses are reused and nothing new is fetched.
    entities = fetch(wm, document_entities(), "sitelinks")
    sitelinks = {q: len(e.get("sitelinks", {})) for q, e in entities.items() if "missing" not in e}
    out = []
    for qid, r in sorted(gaz.items()):
        if qid not in statements or qid not in sitelinks:
            continue
        if tiers.tier(statements[qid], sitelinks[qid]) == "sparse":
            score = round(tiers.score(statements[qid], sitelinks[qid]), 6)
            out.append({"qid": qid, "label": r["label"]["en"], "type": r["type"], "coverage_score": score})
    return out


def slots(rng: random.Random) -> list[dict]:
    out = []
    for split, langs in SLOTS.items():
        for lang, n in langs.items():
            for qtype in cycle(rng, TYPES, n):
                out.append({"split": split, "language": lang, "query_type": qtype, "style": "plain"})
    return out


def cells(pool: list[dict]) -> list[dict]:
    rng = random.Random(SEED)
    slot_list = slots(rng)
    n = len(slot_list)
    entities = rng.sample(pool, n * (RESERVES + 1))
    out = []
    for rank in range(RESERVES + 1):
        roles = cycle(random.Random(f"{SEED}:{rank}"), list(ROLES), n)
        for i, slot in enumerate(slot_list):
            e = entities[rank * n + i]
            out.append(
                {
                    "cell_id": f"t{i + 1:03d}-{rank}",
                    "slot": f"t{i + 1:03d}",
                    "rank": rank,
                    **slot,
                    "role": roles[i],
                    "purpose": random.Random(f"{SEED}:{rank}:{i}").choice(ROLES[roles[i]]),
                    # The sheet's area, region and period columns: the entity's type stands in for the area.
                    "area": ENTITY_TYPES[e["type"]],
                    "region": "",
                    "period": "",
                    "entity_qid": e["qid"],
                    "entity_label": e["label"],
                    "entity_type": e["type"],
                    "coverage_score": e["coverage_score"],
                }
            )
    return out


def main() -> None:
    pool = eligible()
    out = cells(pool)
    with open(CELLS, "w", encoding="utf-8") as f:
        for c in out:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    report = {
        "seed": SEED,
        "eligible": len(pool),
        "eligible_by_type": dict(Counter(e["type"] for e in pool)),
        "slots": dict(Counter(f"{c['split']}/{c['language']}/{c['query_type']}" for c in out if c["rank"] == 0)),
        "cells": len(out),
        "drawn_by_type": dict(Counter(c["entity_type"] for c in out)),
        "tiers": "provisional (decision 0031 fixes them on the frozen snapshot)",
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(f"wrote {CELLS.relative_to(ROOT)}: {len(out)} cells from {len(pool)} eligible sparse entities")


if __name__ == "__main__":
    main()
