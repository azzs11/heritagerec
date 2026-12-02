"""Pools, the author's pilot check of the judge, agreement, and qrels (specification Section 9, decision 0022).

Steps:
    pool       The union of every run's top DEPTH documents per query, with the query and the document's
               title and text: the judge's input. A pair keeps a stable id, so re-pooling later systems adds
               only new pairs and never re-judges old ones. Runs, depth and checksums go in the report.
    pilot      About 100 pairs for the author to label 0-3, blind to systems and to any LLM label: stratified
               by language (50 English, 25 Hindi, 25 Kannada) and, inside each, half from ranks 1-3 and half
               from ranks 4-10 (a pair's best rank over the runs). Dev only; separate from the 15-query
               validation on test.
    relabel    A second, blind pass by the author over the same pilot pairs (sheet v2): the pairs come fresh
               from the pool in a new random order, with no labels. Added on 2 Dec 2026 after the first pass
               held labels that do not fit their pairs (decision 0022, addendum); both passes are kept.
    agreement  The judge's labels against the author's pilot labels: weighted kappa (linear weights, scikit-
               learn) and raw agreement, overall and per language, with the confusion table. Below about 0.4
               the paid-API fallback of the benchmark rules applies. With `--sheet v2`, the second pass is
               used and its agreement with the first pass is reported too. Every sheet row must still show
               the query and title of its pair in the pool, so a sheet sorted in part is caught.
    deep       Diagnostic only (2 Dec 2026): for the dev queries the evaluation left out (no pair judged 2 or
               higher), the pairs at ranks 11 to --depth that the pool does not hold, in their own file. Judged into
               their own output (`judge_api --pairs deep`) and never put in the qrels, so pool depth stays the same
               for every query. `deep-report` then says, per query, whether anything relevant lies below rank 10.
    qrels      The judge's labels as TREC qrels. A pair whose output has no valid score line is listed and left
               out for a rerun; it is never filled in.

Usage:
    uv run python -m src.benchmark.judging pool --split dev [--depth 10] [--runs <run files>]
    uv run python -m src.benchmark.judging pilot --split dev
    uv run python -m src.benchmark.judging relabel --split dev
    uv run python -m src.benchmark.judging agreement --split dev [--sheet v2]
    uv run python -m src.benchmark.judging qrels --split dev
    uv run python -m src.benchmark.judging deep --split dev --depth 20
    uv run python -m src.benchmark.judging deep-report --split dev
Files:
    data/judging/<split>_pool_v1.jsonl             judge input, one pair per line
    data/judging/<split>_pilot_sheet_v1.csv        for the author: fill in `label` (0-3)
    data/judging/<split>_pilot_sheet_v2.csv        the author's blind second pass over the same pairs
    results/judging/<split>_judgements_v1.jsonl    from notebooks/relevance_judge.ipynb
    data/qrels/<split>_v1.qrels                    TREC qrels from the judge
    results/judging/<split>_pool_v1.json, <split>_pilot_agreement_<sheet>.json and .md
    data/judging/<split>_deep_v1.jsonl, results/judging/<split>_deep_judgements_v1.jsonl, <split>_deep_v1.json/.md
"""

import argparse
import csv
import gzip
import hashlib
import json
import random
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from src.benchmark.judge_prompt import cut
from src.corpus.wikimedia import ROOT

DATA = ROOT / "data/judging"
RESULTS = ROOT / "results/judging"
QRELS = ROOT / "data/qrels"
RUNS = ROOT / "results/retrieval/runs"
RECORDS = ROOT / "data/corpus_v1/records.jsonl.gz"
QUERIES = ROOT / "data/queries"
DEPTH = 10
PILOT = {"en": 50, "hi": 25, "kn": 25}
PILOT_SEED = 20261123
RELABEL_SEED = 20261202
SHEET_FIELDS = ["pair_id", "query", "title", "text", "label", "notes"]
LABELS = (0, 1, 2, 3)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def pair_id(qid: str, doc: str) -> str:
    return hashlib.sha1(f"{qid}\t{doc}".encode()).hexdigest()[:12]


def read_run(path: Path, depth: int) -> dict[str, list[str]]:
    """Each query's top `depth` documents by the rank column, then any more in trec_eval's own top `depth`.

    trec_eval (and so ir-measures) ignores the rank column: it sorts by score, highest first, and breaks ties by
    document id, highest first. Where scores tie at the cut the two orders differ, and pooling by rank alone left
    documents in a scored top 10 without a judgement (found 2 Dec 2026: BGE-M3, six documents). The union keeps
    every pair pooled by rank (already judged) and covers exactly what the evaluator scores. Pooling every
    document tied at the cut instead was tried and dropped: PPR ties dozens of documents at the cut.
    """
    ranked: dict[str, list[tuple[int, float, str]]] = defaultdict(list)
    for line in path.open(encoding="utf-8"):
        qid, _, doc, rank, score, *_ = line.split()
        ranked[qid].append((int(rank), float(score), doc))
    out = {}
    for q, hits in ranked.items():
        by_rank = [d for _, _, d in sorted(hits)[:depth]]
        by_score = [d for _, d in sorted(((s, d) for _, s, d in hits), reverse=True)[:depth]]
        out[q] = by_rank + [d for d in by_score if d not in by_rank]
    return out


def read_queries(split: str) -> list[dict]:
    path = QUERIES / f"{split}_v1.jsonl"
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def documents(ids: set[str]) -> dict[str, dict]:
    out = {}
    with gzip.open(RECORDS, "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["id"] in ids:
                out[rec["id"]] = {"title": rec["title"], "text": rec["text"], "language": rec["language"]}
    return out


def pair_rows(best: dict, queries: dict, docs: dict) -> list[dict]:
    rows = []
    for (qid, doc), entry in sorted(best.items()):
        q, d = queries[qid], docs[doc]
        rows.append(
            {
                "pair_id": pair_id(qid, doc),
                "qid": qid,
                "query": q["text"],
                "query_language": q["language"],
                "doc_id": doc,
                "doc_language": d["language"],
                "title": d["title"],
                "text": cut(d["text"]),
                "best_rank": entry["best_rank"],
                "runs": entry["runs"],
            }
        )
    return rows


def ranked_pairs(runs: list[Path], depth: int, keep) -> dict[tuple[str, str], dict]:
    best: dict[tuple[str, str], dict] = {}
    for path in runs:
        for qid, docs in read_run(path, depth).items():
            if not keep(qid):
                continue
            for rank, doc in enumerate(docs, 1):
                entry = best.setdefault((qid, doc), {"best_rank": rank, "runs": {}})
                entry["best_rank"] = min(entry["best_rank"], rank)
                entry["runs"][path.stem] = rank
    return best


def unscored_queries(split: str) -> list[str]:
    summary = ROOT / f"results/benchmark/{split}_v1/summary.json"
    if not summary.exists():
        raise SystemExit(f"{summary.relative_to(ROOT)} is missing: run src.benchmark.evaluate first")
    return sorted(json.loads(summary.read_text(encoding="utf-8"))["queries_without_relevant_judgement"])


def deep(split: str, depth: int) -> None:
    # Also on test: analysis plan S8 reports corpus gaps to depth 20 from this diagnostic pool (never in the qrels).
    wanted = set(unscored_queries(split))
    queries = {q["qid"]: q for q in read_queries(split)}
    pooled = {r["pair_id"] for r in map(json.loads, (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8"))}
    # Translated runs carry the same query ids, so they are read too, as in the pool.
    runs = sorted(RUNS.glob(f"*_{split}_v1.trec"))
    best = {k: v for k, v in ranked_pairs(runs, depth, wanted.__contains__).items() if pair_id(*k) not in pooled}
    rows = pair_rows(best, queries, documents({d for _, d in best}))
    out = DATA / f"{split}_deep_v1.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{out.relative_to(ROOT)}: {len(rows)} pairs below the pool for {len(wanted)} queries, depth {depth}")


def deep_report(split: str) -> None:
    pool_rows = [json.loads(line) for line in (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8")]
    deep_rows = [json.loads(line) for line in (DATA / f"{split}_deep_v1.jsonl").open(encoding="utf-8")]
    labels = {}
    for path in (RESULTS / f"{split}_judgements_v1.jsonl", RESULTS / f"{split}_deep_judgements_v1.jsonl"):
        if path.exists():
            for line in path.open(encoding="utf-8"):
                r = json.loads(line)
                labels[r["pair_id"]] = r
    queries = {q["qid"]: q for q in read_queries(split)}
    per_query = {}
    for qid in unscored_queries(split):
        top = [r for r in pool_rows if r["qid"] == qid]
        below = [r for r in deep_rows if r["qid"] == qid]
        unjudged = [r["pair_id"] for r in below if labels.get(r["pair_id"], {}).get("label") is None]
        found = sorted(
            (
                {
                    "doc_id": r["doc_id"],
                    "title": r["title"],
                    "label": labels[r["pair_id"]]["label"],
                    "best_rank": r["best_rank"],
                    "runs": r["runs"],
                    "rationale": labels[r["pair_id"]]["rationale"],
                }
                for r in below
                if (labels.get(r["pair_id"], {}).get("label") or 0) >= 2
            ),
            key=lambda x: (-x["label"], x["best_rank"]),
        )
        per_query[qid] = {
            "text": queries[qid]["text"],
            "language": queries[qid]["language"],
            "query_type": queries[qid].get("query_type", ""),
            "top10_pairs": len(top),
            "top10_labels": dict(sorted(Counter(labels[r["pair_id"]]["label"] for r in top).items())),
            "below_pairs": len(below),
            "below_unjudged": len(unjudged),
            "below_labels": dict(
                sorted(Counter(labels[r["pair_id"]]["label"] for r in below if r["pair_id"] not in unjudged).items())
            ),
            "relevant_below": found,
            "reading": "retrieval miss" if found else ("not judged yet" if unjudged else "nothing relevant pooled"),
        }
    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": commit(),
        "note": "diagnostic only; these labels are not in the qrels",
        "queries": per_query,
        "readings": dict(Counter(v["reading"] for v in per_query.values())),
    }
    out = RESULTS / f"{split}_deep_v1"
    out.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    lines = [
        "# Dev queries with nothing judged 2 or higher: below the pool",
        "",
        f"Generated by `src/benchmark/judging.py` on {report['generated'][:10]} at commit `{report['commit']}`. "
        "Diagnostic only: the pairs below rank 10 are judged by the same judge and prompt but are not in the qrels. "
        "A retrieval miss means some run ranks a document judged 2 or 3 below its top 10; nothing relevant pooled "
        "means none of the runs ranks one in its top 20 either (a likely corpus gap, not a proof of one).",
        "",
        "| Query | Type | Language | Top-10 labels | Below-10 pairs | Below-10 labels | Reading |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for qid, v in per_query.items():
        lines.append(
            f"| {qid}: {v['text'][:70]} | {v['query_type']} | {v['language']} | {v['top10_labels']} | "
            f"{v['below_pairs']} | {v['below_labels']} | {v['reading']} |"
        )
    lines += ["", "Documents judged 2 or higher below rank 10:", ""]
    for qid, v in per_query.items():
        for x in v["relevant_below"]:
            lines.append(
                f"- {qid}: {x['title']} (label {x['label']}, best rank {x['best_rank']}): {x['rationale'][-200:]}"
            )
    out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print(json.dumps(report["readings"]))


def pilot_pairs(split: str) -> list[tuple[str, str]]:
    """(query, document) of every pair on the first pilot sheet, read from the judgements file."""
    sheet = DATA / f"{split}_pilot_sheet_v1.csv"
    judged = RESULTS / f"{split}_judgements_v1.jsonl"
    if not sheet.exists() or not judged.exists():
        return []
    ids = {r["pair_id"] for r in csv.DictReader(sheet.open(encoding="utf-8-sig"))}
    found = {r["pair_id"]: (r["qid"], r["doc_id"]) for r in map(json.loads, judged.open(encoding="utf-8"))}
    missing = sorted(ids - set(found))
    if missing:
        raise SystemExit(f"{len(missing)} pilot pairs have no judgement, e.g. {missing[:3]}")
    return sorted(found[i] for i in ids)


def pool(split: str, depth: int, runs: list[Path]) -> None:
    if split == "test":
        from src.benchmark.evaluate import plan_committed

        if not plan_committed():
            raise SystemExit("the test pool is built only after docs/plan/analysis_plan.md is committed")
    queries = {q["qid"]: q for q in read_queries(split)}
    runs = runs or sorted(RUNS.glob(f"*_{split}_v1.trec"))
    if not runs:
        raise SystemExit(f"no run files for {split} in {RUNS}")
    for path in runs:
        unknown = set(read_run(path, depth)) - set(queries)
        if unknown:
            raise SystemExit(f"{path.name}: query {sorted(unknown)[0]} is not a {split} query")
    best = ranked_pairs(runs, depth, lambda _: True)
    # The pilot pairs are the judge's validation sample: they stay in the pool (and the qrels) even when no current
    # run ranks them in its top 10 any more (a linker repair moved q182's, for example).
    for qid, doc in pilot_pairs(split):
        best.setdefault((qid, doc), {"best_rank": None, "runs": {"pilot": None}})
    docs = documents({d for _, d in best})
    missing = sorted({d for _, d in best} - set(docs))
    if missing:
        raise SystemExit(f"{len(missing)} pooled documents are not in the snapshot, e.g. {missing[:3]}")
    out = DATA / f"{split}_pool_v1.jsonl"
    old = {}
    if out.exists():
        old = {r["pair_id"]: r for r in map(json.loads, out.open(encoding="utf-8"))}
    rows = pair_rows(best, queries, docs)
    DATA.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    per_query = Counter(r["qid"] for r in rows)
    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": commit(),
        "split": split,
        "depth": depth,
        "runs": {p.stem: sha256(p) for p in runs},
        "pairs": len(rows),
        "new_pairs": sum(1 for r in rows if r["pair_id"] not in old),
        "queries": len(per_query),
        "pairs_per_query": {"min": min(per_query.values()), "max": max(per_query.values())},
        "pairs_by_query_language": dict(Counter(r["query_language"] for r in rows)),
        "pool_sha256": sha256(out),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{split}_pool_v1.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{out.relative_to(ROOT)}: {len(rows)} pairs for {len(per_query)} queries from {len(runs)} runs")


def pilot(split: str) -> None:
    rows = [json.loads(line) for line in (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8")]
    rng = random.Random(PILOT_SEED)
    picked = []
    for lang, n in PILOT.items():
        top = sorted(
            (r for r in rows if r["query_language"] == lang and r["best_rank"] <= 3), key=lambda r: r["pair_id"]
        )
        rest = sorted(
            (r for r in rows if r["query_language"] == lang and r["best_rank"] > 3), key=lambda r: r["pair_id"]
        )
        half = n // 2
        take_top = min(len(top), n - min(len(rest), half))
        take_rest = min(len(rest), n - take_top)
        picked += rng.sample(top, take_top) + rng.sample(rest, take_rest)
    rng.shuffle(picked)  # no order by system, rank or language
    write_sheet(DATA / f"{split}_pilot_sheet_v1.csv", picked)


def write_sheet(out: Path, rows: list[dict]) -> None:
    if out.exists() and any(r.get("label", "").strip() for r in csv.DictReader(out.open(encoding="utf-8-sig"))):
        raise SystemExit(f"{out.name} already has the author's labels; it is never rewritten")
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r[k] for k in ("pair_id", "query", "title", "text")} | {"label": "", "notes": ""})
    print(f"{out.relative_to(ROOT)}: {len(rows)} pairs ({Counter(r['query_language'] for r in rows)})")


def relabel(split: str) -> None:
    pool_rows = {r["pair_id"]: r for r in map(json.loads, (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8"))}
    first = DATA / f"{split}_pilot_sheet_v1.csv"
    ids = [r["pair_id"] for r in csv.DictReader(first.open(encoding="utf-8-sig"))]
    missing = [i for i in ids if i not in pool_rows]
    if missing:
        raise SystemExit(f"{len(missing)} pilot pairs are not in the pool, e.g. {missing[:3]}")
    # A new order, so the second pass cannot follow the first one's sequence.
    rows = [pool_rows[i] for i in sorted(ids)]
    random.Random(RELABEL_SEED).shuffle(rows)
    write_sheet(DATA / f"{split}_pilot_sheet_v2.csv", rows)


def read_sheet(path: Path, pool_rows: dict[str, dict]) -> dict[str, int]:
    """The author's labels by pair id, after checking every row still belongs to its pair."""
    sheet = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    bad = [r["pair_id"] for r in sheet if r["label"].strip() not in {"0", "1", "2", "3"}]
    if bad:
        raise SystemExit(f"label must be 0, 1, 2 or 3; missing or wrong for {len(bad)} pairs, e.g. {bad[:3]}")
    moved = [
        r["pair_id"]
        for r in sheet
        if r["pair_id"] not in pool_rows
        or (r["query"].strip(), r["title"].strip())
        != (pool_rows[r["pair_id"]]["query"].strip(), pool_rows[r["pair_id"]]["title"].strip())
    ]
    if moved:
        raise SystemExit(
            f"{path.name}: {len(moved)} rows no longer match their pair (sorted in part?), e.g. {moved[:3]}"
        )
    return {r["pair_id"]: int(r["label"]) for r in sheet}


def judgements(split: str) -> dict[str, dict]:
    path = RESULTS / f"{split}_judgements_v1.jsonl"
    out = {}
    for line in path.open(encoding="utf-8"):
        r = json.loads(line)
        out[r["pair_id"]] = r  # a rerun of a pair replaces its earlier line
    return out


def agreement(split: str, sheet_version: str = "v1") -> None:
    from sklearn.metrics import cohen_kappa_score

    pool_rows = {r["pair_id"]: r for r in map(json.loads, (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8"))}
    labels = read_sheet(DATA / f"{split}_pilot_sheet_{sheet_version}.csv", pool_rows)
    judged = judgements(split)
    pairs = [(p, a, judged.get(p, {}).get("label")) for p, a in labels.items()]
    unjudged = [p for p, _, j in pairs if j is None]
    pairs = [(p, a, j) for p, a, j in pairs if j is not None]

    def stats(group):
        author = [a for _, a, _ in group]
        judge = [j for _, _, j in group]
        if not group:
            return {"n": 0}
        return {
            "n": len(group),
            # Every label is passed, so a label nobody used still counts in the weights.
            "weighted_kappa_linear": round(
                float(cohen_kappa_score(author, judge, weights="linear", labels=list(LABELS))), 3
            ),
            # Unweighted and binary ({0,1} against {2,3}) kappa as well, the forms published judge studies report
            # (Farzi and Dietz, SIGIR 2025), so this judge can be compared with them.
            "kappa_unweighted": round(float(cohen_kappa_score(author, judge, labels=list(LABELS))), 3),
            "kappa_binary_2plus": round(
                float(cohen_kappa_score([int(x >= 2) for x in author], [int(x >= 2) for x in judge], labels=[0, 1])), 3
            ),
            "raw_agreement": round(sum(a == j for a, j in zip(author, judge, strict=True)) / len(group), 3),
            "confusion_author_by_judge": [
                [sum(1 for a, j in zip(author, judge, strict=True) if a == x and j == y) for y in LABELS]
                for x in LABELS
            ],
        }

    by_lang = defaultdict(list)
    for p in pairs:
        by_lang[pool_rows[p[0]]["query_language"]].append(p)
    sample = next(iter(judged.values()), {})
    report = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": commit(),
        "sheet": f"{split}_pilot_sheet_{sheet_version}.csv",
        "judge": {k: sample.get(k) for k in ("model", "revision", "prompt_version", "prompt_sha256")},
        "overall": stats(pairs),
        "by_query_language": {lang: stats(g) for lang, g in sorted(by_lang.items())},
        "pairs_without_a_judge_label": unjudged,
        "fallback_rule": "below about 0.4 weighted kappa, the paid-API judge runs too and both are reported",
    }
    if sheet_version != "v1":
        # The author against the author: the same pairs, first pass (rows) against this pass (columns).
        first = read_sheet(DATA / f"{split}_pilot_sheet_v1.csv", pool_rows)
        report["author_first_pass_against_this_pass"] = stats([(p, first[p], a) for p, a in labels.items()])
    out = RESULTS / f"{split}_pilot_agreement_{sheet_version}"
    out.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    lines = [
        "# Relevance judge: pilot agreement with the author",
        "",
        f"Sheet: `data/judging/{report['sheet']}`. Generated by `src/benchmark/judging.py` on {report['generated'][:10]} at commit `{report['commit']}` "
        f"(decision 0022). Judge: {report['judge']['model']} at `{report['judge']['revision']}`, prompt "
        f"{report['judge']['prompt_version']}. Weighted kappa uses linear weights over labels 0-3.",
        "",
        "| Group | Pairs | Weighted kappa | Unweighted kappa | Binary kappa (2+) | Raw agreement |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, s in [("overall", report["overall"]), *report["by_query_language"].items()]:
        if s["n"]:
            lines.append(
                f"| {name} | {s['n']} | {s['weighted_kappa_linear']} | {s['kappa_unweighted']} | "
                f"{s['kappa_binary_2plus']} | {s['raw_agreement']} |"
            )
    lines += ["", "Confusion, overall (rows: author 0-3, columns: judge 0-3):", ""]
    lines += ["| | 0 | 1 | 2 | 3 |", "| --- | --- | --- | --- | --- |"]
    for x, counts in zip(LABELS, report["overall"].get("confusion_author_by_judge", []), strict=False):
        lines.append(f"| {x} | " + " | ".join(map(str, counts)) + " |")
    retest = report.get("author_first_pass_against_this_pass")
    if retest:
        lines += [
            "",
            "The author's first pass (v1) against this pass, same pairs: "
            f"weighted kappa {retest['weighted_kappa_linear']}, raw agreement {retest['raw_agreement']} "
            f"({retest['n']} pairs). Confusion (rows: first pass 0-3, columns: this pass 0-3):",
            "",
            "| | 0 | 1 | 2 | 3 |",
            "| --- | --- | --- | --- | --- |",
        ]
        for x, counts in zip(LABELS, retest["confusion_author_by_judge"], strict=True):
            lines.append(f"| {x} | " + " | ".join(map(str, counts)) + " |")
    if unjudged:
        lines += ["", f"{len(unjudged)} pilot pairs have no judge label yet."]
    out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            report["overall"]
            | {"by_language": {k: v.get("weighted_kappa_linear") for k, v in report["by_query_language"].items()}}
        )
    )


def qrels(split: str) -> None:
    pool_rows = [json.loads(line) for line in (DATA / f"{split}_pool_v1.jsonl").open(encoding="utf-8")]
    judged = judgements(split)
    QRELS.mkdir(parents=True, exist_ok=True)
    out = QRELS / f"{split}_v1.qrels"
    missing, unparsed = [], []
    with open(out, "w", encoding="utf-8") as f:
        for r in pool_rows:
            j = judged.get(r["pair_id"])
            if j is None:
                missing.append(r["pair_id"])
            elif j.get("label") is None:
                unparsed.append(r["pair_id"])
            else:
                f.write(f"{r['qid']} 0 {r['doc_id']} {j['label']}\n")
    print(f"{out.relative_to(ROOT)}: {len(pool_rows) - len(missing) - len(unparsed)} judged pairs")
    if missing or unparsed:
        print(
            f"not in the qrels: {len(missing)} pairs not judged yet, {len(unparsed)} with no valid score line (rerun)"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["pool", "pilot", "relabel", "agreement", "qrels", "deep", "deep-report"])
    parser.add_argument("--split", default="dev")
    parser.add_argument("--depth", type=int, default=DEPTH)
    parser.add_argument("--runs", type=Path, nargs="*", default=[])
    parser.add_argument("--sheet", default="v1", choices=["v1", "v2"], help="agreement: which pilot sheet")
    args = parser.parse_args()
    if args.step == "pool":
        pool(args.split, args.depth, args.runs)
    elif args.step == "agreement":
        agreement(args.split, args.sheet)
    elif args.step == "deep":
        deep(args.split, args.depth)
    elif args.step == "deep-report":
        deep_report(args.split)
    else:
        {"pilot": pilot, "relabel": relabel, "qrels": qrels}[args.step](args.split)


if __name__ == "__main__":
    main()
