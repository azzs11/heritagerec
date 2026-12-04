"""S9 as a graph-quality result: what the integrity constraints found, how each was handled, how often a flagged
violation was a real error, and which queries the repairs reached (decision 0043).

The retrieval test of S9 could not run on test (the repairs change the linked seeds of one query; the plan's paired
test needs two; analysis plan Section 8). This reports what the files do show, without a new test:

    found        violations per constraint (results/graph/constraints_v1.json)
    handled      automatic repairs (data/graph/repairs_v1.jsonl) and the author's budget sheet
                 (data/graph/repair_sheet_v1.csv: keep, repair or drop, with a reason)
    precision    among violations the author reviewed, the share that were real errors (repair or drop), with a
                 Wilson 95% interval: how far a constraint can be trusted to flag errors without review
    budget       the share of budgeted violations, and of the documents they touch, the 50 reviewed rows cover
    reach        per split, the queries whose region-and-period seeds differ between the raw and the repaired graph,
                 and their NDCG@10 under PageRank from each (ppr_rp_raw_hub0 against ppr_rp_hub0)

Usage:
    uv run python -m src.graph.repair_report
Output:
    results/graph/repair_quality_v1.json and .md
"""

import csv
import json
from collections import Counter
from datetime import UTC, datetime

from statsmodels.stats.proportion import proportion_confint

from src.benchmark.tier_analysis import read_per_query
from src.corpus.wikimedia import ROOT

OUT = ROOT / "results/graph/repair_quality_v1"
CONSTRAINTS = {
    "C1": "a place in India with a point outside India's box",
    "C2": "a name that is one entity's alias and another's main label",
    "C3": "two entities sharing a main label",
    "C4": "a person born after their death",
    "C5": "an India entity located in a non-India entity",
}
AUTOMATIC, BUDGETED = ("C1", "C2"), ("C3", "C4", "C5")


def wilson(k: int, n: int) -> list[float] | None:
    return [float(x) for x in proportion_confint(k, n, method="wilson")] if n else None


def seeds(path) -> dict[str, str]:
    return {r[0]: (r[1] if len(r) > 1 else "") for r in csv.reader(open(path, encoding="utf-8"), delimiter="\t") if r}


def reach(split: str) -> dict:
    repaired = seeds(ROOT / f"data/queries/{split}_v1_rp_seeds.tsv")
    raw = seeds(ROOT / f"data/queries/{split}_v1_rp_raw_seeds.tsv")
    changed = sorted(q for q in repaired if raw.get(q) != repaired[q])
    ndcg = read_per_query(ROOT / f"results/benchmark/{split}_v1/per_query.tsv")
    a, b = ndcg[f"ppr_rp_hub0_{split}_v1"], ndcg[f"ppr_rp_raw_hub0_{split}_v1"]
    rows = [{"qid": q, "scored": q in a, "repaired": a.get(q), "raw": b.get(q)} for q in changed]
    common = sorted(set(a) & set(b))
    same = sum(1 for q in common if a[q] == b[q])
    return {"queries_with_seeds": len(repaired), "seeds_changed": len(changed), "queries": rows,
            "scored_queries": len(common), "scored_queries_identical": same}  # fmt: skip


def build() -> dict:
    report = json.loads((ROOT / "results/graph/constraints_v1.json").read_text())
    violations = report["violations"]
    found = Counter(v["constraint"] for v in violations)
    actions = Counter(json.loads(line)["constraint"] for line in open(ROOT / "data/graph/repairs_v1.jsonl"))
    sheet = list(csv.DictReader(open(ROOT / "data/graph/repair_sheet_v1.csv", encoding="utf-8")))
    decisions = Counter((r["constraint"], r["decision"].strip().lower()) for r in sheet)

    rows = {}
    for c, meaning in CONSTRAINTS.items():
        reviewed = sum(n for (k, _), n in decisions.items() if k == c)
        errors = decisions[(c, "repair")] + decisions[(c, "drop")]
        rows[c] = {"meaning": meaning, "found": found[c],
                   "handled": "automatic rule" if c in AUTOMATIC else "author's budget sheet",
                   "automatic_actions": actions[c],
                   "reviewed": reviewed, "keep": decisions[(c, "keep")], "repair": decisions[(c, "repair")],
                   "drop": decisions[(c, "drop")], "not_reviewed": found[c] - reviewed if c in BUDGETED else 0,
                   "precision": errors / reviewed if reviewed else None, "precision_ci95": wilson(errors, reviewed)}  # fmt: skip

    budgeted = [v for v in violations if v["constraint"] in BUDGETED]
    reviewed_docs = sum(int(r["documents"] or 0) for r in sheet)
    all_docs = sum(v.get("documents", 0) for v in budgeted)
    reviewed_total = sum(r["reviewed"] for r in rows.values())
    errors_total = sum(r["repair"] + r["drop"] for r in rows.values())
    return {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "constraints": rows,
        "budget": {
            "size": report["budget"],
            "budgeted_violations": len(budgeted),
            "reviewed": len(sheet),
            "documents_in_reviewed": reviewed_docs,
            "documents_in_all_budgeted": all_docs,
            "document_share_reviewed": reviewed_docs / all_docs if all_docs else None,
            "precision": errors_total / reviewed_total if reviewed_total else None,
            "precision_ci95": wilson(errors_total, reviewed_total),
        },  # fmt: skip
        "reach": {split: reach(split) for split in ("dev", "test")},
    }


def markdown(r: dict) -> str:
    def pct(x):
        return "n/a" if x is None else f"{100 * x:.0f}%"

    lines = ["# Graph repair as a quality result (S9, decision 0043)", "",
             f"Generated {r['generated'][:10]} by `src/graph/repair_report.py` from `results/graph/constraints_v1.json`, "
             "`data/graph/repairs_v1.jsonl`, `data/graph/repair_sheet_v1.csv` and the dev and test evaluations; do not "
             "edit by hand. S9's paired retrieval test could not run on test (analysis plan Section 8); this reports "
             "what the files show instead.", "",
             "## What each constraint found, and how often it was a real error", "",
             "| Constraint | Meaning | Found | Handled by | Reviewed | Keep | Repair | Drop | Real errors among reviewed [95% CI] |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for c, x in r["constraints"].items():
        ci = f" [{pct(x['precision_ci95'][0])}, {pct(x['precision_ci95'][1])}]" if x["precision_ci95"] else ""
        handled = x["handled"] + (f" ({x['automatic_actions']} actions)" if x["automatic_actions"] else "")
        lines.append(f"| {c} | {x['meaning']} | {x['found']} | {handled} | {x['reviewed']} | {x['keep']} | "
                     f"{x['repair']} | {x['drop']} | {pct(x['precision'])}{ci} |")  # fmt: skip
    b = r["budget"]
    ci = b["precision_ci95"]
    lines += ["", "## How far the budget went", "",
              f"The budget of {b['size']} rows covered {b['reviewed']} of {b['budgeted_violations']} violations of C3-C5 "
              f"(ranked by the documents they touch), and {b['documents_in_reviewed']:,} of "
              f"{b['documents_in_all_budgeted']:,} document links involved ({pct(b['document_share_reviewed'])}). "
              f"Of the reviewed rows, {pct(b['precision'])} were real errors"
              + (f" (95% CI {pct(ci[0])} to {pct(ci[1])})" if ci else "") + ".", "",
              "## Which queries the repairs reached", "",
              "| Split | Queries | Seeds changed | Query | Scored | PageRank NDCG@10 repaired | Raw |",
              "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for split, x in r["reach"].items():
        for q in x["queries"] or [{"qid": "none", "scored": False, "repaired": None, "raw": None}]:
            fmt = lambda v: "n/a" if v is None else f"{v:.3f}"  # noqa: E731
            lines.append(f"| {split} | {x['queries_with_seeds']} | {x['seeds_changed']} | {q['qid']} | "
                         f"{'yes' if q['scored'] else 'no'} | {fmt(q['repaired'])} | {fmt(q['raw'])} |")  # fmt: skip
        lines.append(f"| {split} | | | all scored | {x['scored_queries']} | identical on "
                     f"{x['scored_queries_identical']} | |")  # fmt: skip
    return "\n".join(lines) + "\n"


def main() -> None:
    r = build()
    OUT.with_suffix(".json").write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8")
    OUT.with_suffix(".md").write_text(markdown(r), encoding="utf-8")
    print(f"wrote {OUT.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
