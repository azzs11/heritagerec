"""Quality gate: re-run BM25 and BM25+RM3 on the dev queries and fail if nDCG@10 or Recall@100 drops below the
stored baseline.

Two commands:

    uv run python scripts/quality_gate.py baseline
        Reads the committed dev evaluation (results/benchmark/dev_v1/summary.json) and writes
        results/benchmark/gate_baseline.json: the two means per system, where they came from, and the checksums of
        the queries and qrels they were measured on. Changing the baseline is a commit of its own, so a drop cannot
        be hidden by the change that causes it.

    uv run python scripts/quality_gate.py check [--out results/gate]
        Retrieves with the code in src/retrieval/bm25.py over the local BM25 indexes (built from the passages by
        `uv run python -m src.retrieval.bm25 index`), scores with the measures of src/benchmark/evaluate.py
        (ir_measures), and compares. Exit 0 when no measure is below its baseline by more than the tolerance,
        1 otherwise, 2 when the inputs are not the ones the baseline was measured on. The run files and a report
        (gate_report.json, gate_report.md) go to --out; the committed run files are never touched.

Dev queries only: the test queries and qrels are sealed, and the gate refuses any other query file.
"""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SUMMARY = ROOT / "results/benchmark/dev_v1/summary.json"
BASELINE = ROOT / "results/benchmark/gate_baseline.json"
QUERIES = ROOT / "data/queries/dev_v1.tsv"
QRELS = ROOT / "data/qrels/dev_v1.qrels"
SYSTEMS = {"bm25_dev_v1": False, "bm25_rm3_dev_v1": True}  # name -> RM3
GATED = ["nDCG@10", "R(rel=2)@100"]
# BM25 is deterministic for a fixed index; the tolerance absorbs float noise only, far below any real change.
TOLERANCE = 1e-4


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def write_baseline() -> None:
    s = json.loads(SUMMARY.read_text(encoding="utf-8"))
    if s["split"] != "dev":
        raise SystemExit(f"{rel(SUMMARY)} is not a dev evaluation")
    baseline = {
        "source": {"file": rel(SUMMARY), "sha256": sha256(SUMMARY), "built": s["built"], "commit": s["commit"]},
        "queries": s["inputs"]["queries"],
        "qrels": s["inputs"]["qrels"],
        "queries_scored": s["queries_scored"],
        "measures": GATED,
        "tolerance": TOLERANCE,
        "systems": {
            name: {
                "run_file": s["systems"][name]["file"],
                "run_sha256": s["systems"][name]["sha256"],
                **{m: s["systems"][name]["measures"][m]["mean"] for m in GATED},
            }
            for name in SYSTEMS
        },
    }
    BASELINE.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(baseline, indent=2))


def retrieve(out: Path) -> dict[str, Path]:
    from src.retrieval.bm25 import PASSAGE_DEPTH, max_passage, searchers

    rows = list(csv.reader(open(QUERIES, encoding="utf-8"), delimiter="\t"))
    paths = {}
    for name, rm3 in SYSTEMS.items():
        by_lang = searchers(rm3)
        path = out / f"{name}.trec"
        # The same lines src/retrieval/bm25.py writes, so an unchanged system gives a byte-identical file.
        with open(path, "w", encoding="utf-8") as f:
            for qid, lang, text in rows:
                hits = [(h.docid, h.score) for h in by_lang[lang].search(text, k=PASSAGE_DEPTH)]
                for rank, (doc, score) in enumerate(max_passage(hits), 1):
                    f.write(f"{qid} Q0 {doc} {rank} {score:.6f} {name}\n")
        paths[name] = path
    return paths


def score(run_path: Path) -> dict[str, float]:
    import ir_measures
    import numpy as np

    from src.benchmark.evaluate import per_query, read_query_ids, scorable

    qrels = list(ir_measures.read_trec_qrels(str(QRELS)))
    scored, _ = scorable(qrels, read_query_ids(QUERIES))
    values = per_query(qrels, list(ir_measures.read_trec_run(str(run_path))), scored)
    return {m: float(np.mean([values[m][q] for q in scored])) for m in GATED} | {"queries_scored": len(scored)}


def check(out: Path) -> int:
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    # The inputs must be the ones the baseline was measured on (and never the sealed test split).
    for key, path in (("queries", QUERIES), ("qrels", QRELS)):
        if base[key]["file"] != rel(path) or base[key]["sha256"] != sha256(path):
            print(f"refused: {rel(path)} is not the {key} file the baseline was measured on")
            return 2

    out.mkdir(parents=True, exist_ok=True)
    runs = retrieve(out)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    rows, failed = [], []
    for name, path in runs.items():
        got = score(path)
        b = base["systems"][name]
        if got["queries_scored"] != base["queries_scored"]:
            failed.append(f"{name}: {got['queries_scored']} queries scored, baseline {base['queries_scored']}")
        for m in GATED:
            delta = got[m] - b[m]
            ok = delta >= -base["tolerance"]
            rows.append({"system": name, "measure": m, "baseline": b[m], "now": got[m], "delta": delta, "pass": ok})
            if not ok:
                failed.append(f"{name} {m}: {got[m]:.6f} < baseline {b[m]:.6f} (delta {delta:+.6f})")

    report = {
        "checked": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit or "unknown",
        "baseline": rel(BASELINE),
        "tolerance": base["tolerance"],
        "queries_scored": base["queries_scored"],
        "results": rows,
        "runs_identical_to_committed": {n: sha256(p) == base["systems"][n]["run_sha256"] for n, p in runs.items()},
        "passed": not failed,
        "failures": failed,
    }
    (out / "gate_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md = [
        f"Quality gate at commit `{report['commit'][:12]}`: **{'PASS' if report['passed'] else 'FAIL'}** "
        f"({base['queries_scored']} dev queries scored, tolerance {base['tolerance']}). "
        "Written by `scripts/quality_gate.py`.",
        "",
        "| System | Measure | Baseline | Now | Change | |",
        "| --- | --- | --- | --- | --- | --- |",
        *[
            f"| {r['system']} | {r['measure']} | {r['baseline']:.4f} | {r['now']:.4f} | {r['delta']:+.4f} | "
            f"{'pass' if r['pass'] else '**FAIL**'} |"
            for r in rows
        ],
        "",
        "Run files byte-identical to the committed ones: "
        + ", ".join(f"{n} {'yes' if same else 'no'}" for n, same in report["runs_identical_to_committed"].items()),
        "",
    ]
    (out / "gate_report.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    for f in failed:
        print("FAIL:", f)
    return 0 if report["passed"] else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Quality gate on the dev queries")
    parser.add_argument("command", choices=["baseline", "check"])
    parser.add_argument("--out", type=Path, default=ROOT / "results/gate")
    args = parser.parse_args()
    if args.command == "baseline":
        write_baseline()
    else:
        sys.exit(check(args.out))


if __name__ == "__main__":
    main()
