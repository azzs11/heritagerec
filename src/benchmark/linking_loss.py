"""How much of graph retrieval's shortfall is query linking? The linking-loss table (W4, decision 0041).

Reads one evaluation's per-query values and the author's facet marks (`data/queries/dev_facets_v1.csv`), splits the
scored queries into those the author marked with an entity and those described only by region, period and subject,
and for each group gives every system's mean NDCG@10 and Recall@100 with 95% percentile bootstrap intervals. Then,
per group, the linking loss: the oracle run (seeds from the author's marks) minus the linker's run, as a mean
per-query difference with its interval and the evaluator's paired two-sided randomization test. A small loss with a large gap to text says the shortfall is the graph's, not the linker's.

Diagnostic only: the oracle reads marks no real searcher supplies.

Usage:
    uv run python -m src.benchmark.linking_loss --name dev_linking_v1 \
        --pairs oracle_facets_ppr_hub0_dev_v1:ppr_rp_hub0_dev_v1 oracle_facets_ent_ppr_hub0_dev_v1:ppr_hub0_dev_v1
Output (next to the evaluation, results/benchmark/<name>/):
    linking_loss.json and .md
"""

import argparse
import csv
import json
from datetime import UTC, datetime

import numpy as np

from src.benchmark.evaluate import RESAMPLES, SEED, interval, paired_test
from src.benchmark.tier_analysis import read_per_query
from src.corpus.wikimedia import ROOT

RESULTS = ROOT / "results/benchmark"
FACETS = ROOT / "data/queries/dev_facets_v1.csv"
MEASURES = ("nDCG@10", "R(rel=2)@100")


def groups(path=FACETS) -> dict[str, str]:
    """Query id -> "entity" if the author marked one or more entities, else "facets only"."""
    return {
        r["qid"]: "entity" if r["entity"].strip() else "facets only"
        for r in csv.DictReader(open(path, encoding="utf-8-sig"))
    }


def table(per_query: dict[str, dict[str, dict[str, float]]], group_of: dict[str, str], pairs: list[tuple[str, str]]):
    out = {}
    systems = sorted(per_query[MEASURES[0]])
    for g in ("entity", "facets only", "all"):
        means, losses, qs = {}, {}, []
        for m in MEASURES:
            vals = per_query[m]
            qs = sorted(q for q in vals[systems[0]] if g == "all" or group_of.get(q) == g)
            means[m] = {s: {"mean": float(np.mean([vals[s][q] for q in qs])),
                            "ci95": interval(np.array([vals[s][q] for q in qs]))} for s in systems}  # fmt: skip
            for oracle, linker in pairs:
                a, b = np.array([vals[oracle][q] for q in qs]), np.array([vals[linker][q] for q in qs])
                losses.setdefault(f"{oracle} - {linker}", {})[m] = {
                    "mean": float((a - b).mean()), "ci95": interval(a - b), "p": paired_test(a, b)
                }  # fmt: skip
        out[g] = {"queries": len(qs), "means": means, "linking_loss": losses}
    return out


def markdown(name: str, result: dict) -> str:
    lines = [f"# Linking loss: {name}", "", f"Generated {result['generated']} by `src/benchmark/linking_loss.py` from "
             f"`results/benchmark/{name}/per_query.tsv` and `data/queries/dev_facets_v1.csv`; do not edit by hand. "
             "Diagnostic: the oracle runs read the author's facet marks.", ""]  # fmt: skip
    for g, r in result["groups"].items():
        lines += [f"## {g} ({r['queries']} scored queries)", "", "| System | " + " | ".join(MEASURES) + " |",
                  "| --- | " + " | ".join("---" for _ in MEASURES) + " |"]  # fmt: skip
        for s in r["means"][MEASURES[0]]:
            cells = [f"{r['means'][m][s]['mean']:.3f} [{r['means'][m][s]['ci95'][0]:.3f}, "
                     f"{r['means'][m][s]['ci95'][1]:.3f}]" for m in MEASURES]  # fmt: skip
            lines.append(f"| {s} | " + " | ".join(cells) + " |")
        lines += ["", "| Oracle minus linker | " + " | ".join(MEASURES) + " |",
                  "| --- | " + " | ".join("---" for _ in MEASURES) + " |"]  # fmt: skip
        for pair, ms in r["linking_loss"].items():
            cells = [f"{ms[m]['mean']:+.3f} [{ms[m]['ci95'][0]:+.3f}, {ms[m]['ci95'][1]:+.3f}], p {ms[m]['p']:.3f}"
                     for m in MEASURES]  # fmt: skip
            lines.append(f"| {pair} | " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--name", default="dev_linking_v1")
    p.add_argument("--pairs", nargs="+", required=True, help="oracle_run:linker_run")
    a = p.parse_args()
    pairs = [tuple(x.split(":")) for x in a.pairs]
    path = RESULTS / a.name / "per_query.tsv"
    per_query = {m: read_per_query(path, m) for m in MEASURES}
    result = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "settings": {"resamples": RESAMPLES, "seed": SEED, "pairs": [list(x) for x in pairs]},
        "groups": table(per_query, groups(), pairs),
    }
    out = RESULTS / a.name
    (out / "linking_loss.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "linking_loss.md").write_text(markdown(a.name, result))
    print(f"wrote {(out / 'linking_loss.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
