"""Rule-based link prediction with AnyBURL (Meilicke et al. 2019, 2023), on the same split and ranking as the
embedding models (decision 0047 addendum, 6 Dec 2026).

AnyBURL learns path rules from random walks over the training edges ("X located in Y, Y in state Z -> X in state Z")
and scores each candidate by the confidence of the best rule that predicts it. Rules are readable, which matters for a
heritage graph: every predicted link comes with its reason.

Runs as a Java jar (BSD-3-clause, University of Mannheim). Java 21 and the jar are found from ANYBURL_JAR and
JAVA_HOME, or the defaults below. Learning is randomised, so five runs stand in for five seeds; the learning time
(AnyBURL's only real setting) is chosen on validation MRR and test is scored once with it.

    uv run python -m src.graph.rule_prediction run
    uv run python -m src.graph.rule_prediction layer
    uv run python -m src.graph.rule_prediction sheet

`layer` (Phase B, B2 with rules): AnyBURL learns on every edge of the repaired core graph, document links included, and
fills facts that are missing, never adds a second value: for each typed relation, the entities of the relation's kind
(the node types of at least 90% of its heads) that have no edge of it yet get their most confident tail. The RotatE
layer instead gave entities that already had a tail another one, and 16% of its 2,000 edges pointed at Madurai.
Edges whose rule confidence is at least c go to data/graph/predicted_rules_c<100c>_v1/. How often the best tail is
right at each confidence is measured on Phase A's validation edges and saved with the layers; dev chooses c.

`sheet` (Phase C): the SHEET_SIZE most confident edges of the loosest layer whose entity is in the sparse coverage tier,
each with the rule that predicted it (AnyBURL's explanation output), the rule's support on the graph and the rule in
words, for the author to keep or drop against Wikidata and other sources.

Candidates AnyBURL does not list (it returns the top TOP_K) share the lowest score, so the true answer among them gets
the average rank of that tail, as the realistic rank does for any tie.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.corpus.wikimedia import ROOT
from src.graph.link_prediction import (
    CONTEXT_RELATIONS,
    OUT,
    SPLIT_DIR,
    Ranker,
    Triple,
    commit,
    metrics,
    rank_rows,
    read_edges,
    setup,
    write_ranks,
)

JAR = Path(os.environ.get("ANYBURL_JAR", Path.home() / "heritagerec_tools/AnyBURL-23-1x.jar"))
JAVA_HOME = Path(os.environ.get("JAVA_HOME", "/opt/homebrew/opt/openjdk@21"))
WORK = SPLIT_DIR / "anyburl_work"  # gitignored: plain copies of the split, rules and raw predictions
SNAPSHOTS = (10, 50, 100)  # seconds of learning; the snapshot is AnyBURL's main setting
RUNS = 5
TOP_K = 500
THREADS = 4
UNLISTED = -1.0  # AnyBURL confidences are in [0, 1]


def java() -> str:
    path = JAVA_HOME / "bin/java"
    if not path.exists():
        raise SystemExit(f"Java not found at {path}: set JAVA_HOME")
    if not JAR.exists():
        raise SystemExit(f"AnyBURL jar not found at {JAR}: set ANYBURL_JAR")
    return str(path)


def plain_split() -> None:
    """AnyBURL reads headerless head<TAB>relation<TAB>tail files."""
    WORK.mkdir(parents=True, exist_ok=True)
    for name in ("train", "valid", "test"):
        lines = (SPLIT_DIR / f"{name}.tsv").read_text(encoding="utf-8").splitlines()[1:]
        (WORK / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def properties(path: Path, values: dict) -> Path:
    path.write_text("".join(f"{k} = {v}\n" for k, v in values.items()), encoding="utf-8")
    return path


def learn(run: int) -> Path:
    folder = WORK / f"run{run}"
    folder.mkdir(parents=True, exist_ok=True)
    conf = properties(
        folder / "learn.properties",
        {
            "PATH_TRAINING": WORK / "train.txt",
            "PATH_OUTPUT": folder / "rules",
            "SNAPSHOTS_AT": ",".join(map(str, SNAPSHOTS)),
            "WORKER_THREADS": THREADS,
        },
    )
    # Learn exits with status 1 even when it finishes ("Bye, bye"); success is every snapshot's rules on disk.
    subprocess.run([java(), "-Xmx6G", "-cp", str(JAR), "de.unima.ki.anyburl.Learn", str(conf)], check=False)
    missing = [s for s in SNAPSHOTS if not (folder / f"rules-{s}").exists()]
    if missing:
        raise SystemExit(f"AnyBURL wrote no rules for snapshots {missing} in {folder}")
    return folder


def apply(folder: Path, snapshot: int, split: str) -> Path:
    out = folder / f"pred_{split}_{snapshot}"
    conf = properties(
        folder / f"apply_{split}_{snapshot}.properties",
        {
            "PATH_TRAINING": WORK / "train.txt",
            "PATH_VALID": WORK / "valid.txt",
            "PATH_TEST": WORK / f"{split}.txt",
            "PATH_RULES": folder / f"rules-{snapshot}",
            "PATH_OUTPUT": out,
            "TOP_K_OUTPUT": TOP_K,
            "WORKER_THREADS": THREADS,
        },
    )
    subprocess.run([java(), "-Xmx6G", "-cp", str(JAR), "de.unima.ki.anyburl.Apply", str(conf)], check=True)
    return out


def read_predictions(path: Path) -> dict[Triple, dict[str, dict[str, float]]]:
    """AnyBURL's output: a line with the triple, then 'Heads:' and 'Tails:' lines of candidate<TAB>confidence."""
    out: dict = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    for i in range(0, len(lines) - 2, 3):
        triple = tuple(lines[i].split())
        sides = {}
        for line, side in ((lines[i + 1], "head"), (lines[i + 2], "tail")):
            items = line.split(":", 1)[1].strip().split("\t") if ":" in line else []
            sides[side] = {items[j]: float(items[j + 1]) for j in range(0, len(items) - 1, 2)}
        out[triple] = sides  # type: ignore[index]
    return out


def ranks_for(path: Path, triples: list[Triple], ranker: Ranker) -> dict[str, list[float]]:
    preds = read_predictions(path)
    out: dict[str, list[float]] = {"tail": [], "head": []}
    for t in triples:
        for side in ("tail", "head"):
            scores = np.full(len(ranker.nodes), UNLISTED)
            for node, conf in preds.get(t, {}).get(side, {}).items():
                if node in ranker.index:
                    scores[ranker.index[node]] = conf
            out[side].append(ranker.rank(scores, t, side))
    return out


def run() -> None:
    _, _, valid, test, ranker = setup()
    plain_split()
    folders = [learn(i) for i in range(RUNS)]
    # The learning time is chosen on validation with the first run, as the embedding grids use seed 0.
    trials = []
    for snapshot in SNAPSHOTS:
        ranks = ranks_for(apply(folders[0], snapshot, "valid"), valid, ranker)
        trials.append({"snapshot_seconds": snapshot, "valid": metrics(ranks["tail"] + ranks["head"])})
        print("anyburl", trials[-1], flush=True)
    best = max(trials, key=lambda x: (x["valid"]["mrr"], -x["snapshot_seconds"]))["snapshot_seconds"]
    rows, finals = [], []
    for i, folder in enumerate(folders):
        ranks = ranks_for(apply(folder, best, "test"), test, ranker)
        rows += rank_rows("anyburl", i, test, ranks)
        finals.append({"seed": i, "test": metrics(ranks["tail"] + ranks["head"])})
        print("anyburl", finals[-1], flush=True)
    write_ranks("anyburl", rows)
    # Its own file: the embedding training rewrites grid.json whole, and may be running at the same time.
    (OUT / "grid_anyburl.json").write_text(
        json.dumps(
            {
                "anyburl": {
                    "protocol": "v2",
                    "grid": trials,
                    "chosen": {"snapshot_seconds": best},
                    "finals": finals,
                    "jar": JAR.name,
                    "commit": commit(),
                }
            },
            indent=2,
        )
        + "\n"
    )
    # The chosen rules of the first run are kept as the readable explanation of each prediction.
    shutil.copy(folders[0] / f"rules-{best}", OUT / "anyburl_rules.tsv")


THRESHOLDS = (0.05, 0.2, 0.3)  # minimum rule confidence of an added edge; dev chooses


def precision_by_confidence(snapshot: int, thresholds) -> dict:
    """How often AnyBURL's best new tail is the held-out one, among Phase A validation edges at each confidence:
    the estimate of how many added edges are right."""
    _, _, valid, _, ranker = setup()
    preds = read_predictions(WORK / "run0" / f"pred_valid_{snapshot}")
    best = []
    for h, r, t in valid:
        known = ranker.tails[(h, r)]
        for c, conf in sorted(preds.get((h, r, t), {}).get("tail", {}).items(), key=lambda x: -x[1]):
            if c != h and (c == t or ranker.index.get(c) not in known):
                best.append((conf, c == t))
                break
    out = {}
    for c in thresholds:
        hits = [ok for conf, ok in best if conf >= c]
        out[str(c)] = {"n": len(hits), "precision": round(sum(hits) / len(hits), 3) if hits else None}
    return out


MIN_TYPE_SHARE = 0.9
MIN_RELATION_EDGES = 100


def completion_tasks(edges: list[Triple], node_type: dict[str, str]) -> list[Triple]:
    """(entity, relation) pairs to fill, as placeholder triples (entity, relation, entity): AnyBURL is asked only for
    tails, and a self-loop is never an answer."""
    heads = defaultdict(set)
    for h, r, _ in edges:
        if r not in CONTEXT_RELATIONS:
            heads[r].add(h)
    entities = sorted(n for n, t in node_type.items() if t != "document")
    tasks = []
    for r in sorted(heads):
        if len(heads[r]) < MIN_RELATION_EDGES:
            continue
        counts = Counter(node_type.get(h) for h in heads[r])
        kinds, covered = set(), 0
        for kind, c in counts.most_common():
            kinds.add(kind)
            covered += c
            if covered >= MIN_TYPE_SHARE * len(heads[r]):
                break
        tasks += [(e, r, e) for e in entities if node_type[e] in kinds and e not in heads[r]]
    return tasks


def node_types() -> dict[str, str]:
    out = {}
    with gzip.open(ROOT / "data/graph/core_v1/nodes.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            n = json.loads(line)
            out[n["id"]] = "document" if n.get("kind") == "document" else (n.get("type") or "other")
    return out


def layer(thresholds: list[float]) -> None:
    edges = read_edges()
    types = node_types()
    tasks = completion_tasks(edges, types)
    folder = WORK / "full"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "train.txt").write_text("".join(f"{h}\t{r}\t{t}\n" for h, r, t in edges), encoding="utf-8")
    (folder / "valid.txt").write_text("", encoding="utf-8")
    (folder / "tasks.txt").write_text("".join(f"{h}\t{r}\t{t}\n" for h, r, t in tasks), encoding="utf-8")
    snapshot = json.loads((OUT / "grid_anyburl.json").read_text())["anyburl"]["chosen"]["snapshot_seconds"]
    conf = properties(
        folder / "learn.properties",
        {
            "PATH_TRAINING": folder / "train.txt",
            "PATH_OUTPUT": folder / "rules",
            "SNAPSHOTS_AT": snapshot,
            "WORKER_THREADS": THREADS,
        },
    )
    subprocess.run([java(), "-Xmx6G", "-cp", str(JAR), "de.unima.ki.anyburl.Learn", str(conf)], check=False)
    conf = properties(
        folder / "apply.properties",
        {
            "PATH_TRAINING": folder / "train.txt",
            "PATH_VALID": folder / "valid.txt",
            "PATH_TEST": folder / "tasks.txt",
            "PATH_RULES": folder / f"rules-{snapshot}",
            "PATH_OUTPUT": folder / "pred",
            "TOP_K_OUTPUT": 20,
            "WORKER_THREADS": THREADS,
        },
    )
    subprocess.run([java(), "-Xmx6G", "-cp", str(JAR), "de.unima.ki.anyburl.Apply", str(conf)], check=True)
    existing = set(edges)
    linked = {(h, t) for h, _, t in edges} | {(t, h) for h, _, t in edges}
    preds = []
    for (h, r, _), sides in read_predictions(folder / "pred").items():
        for t, c in sorted(sides["tail"].items(), key=lambda x: -x[1]):
            if t != h and (h, r, t) not in existing and (h, t) not in linked and types.get(t) != "document":
                preds.append({"head": h, "relation": r, "tail": t, "probability": c})
                break
    preds.sort(key=lambda x: (-x["probability"], x["head"], x["relation"]))
    report = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "decision": "0047",
        "exploratory": True,
        "origin": "anyburl",
        "snapshot_seconds": snapshot,
        "tasks": len(tasks),
        "tasks_by_relation": dict(Counter(r for _, r, _ in tasks).most_common()),
        "predicted": len(preds),
        "validation_precision": precision_by_confidence(snapshot, thresholds),
        "layers": {},
    }
    for c in thresholds:
        chosen = [p for p in preds if p["probability"] >= c]
        name = f"predicted_rules_c{round(c * 100):02d}"
        out = ROOT / f"data/graph/{name}_v1"
        out.mkdir(parents=True, exist_ok=True)
        with gzip.open(out / "edges.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("source\trelation\ttarget\tlayer\torigin\tprobability\n")
            for p in chosen:
                f.write(f"{p['head']}\t{p['relation']}\t{p['tail']}\tpredicted\tanyburl\t{p['probability']:.6f}\n")
        report["layers"][name] = {
            "min_confidence": c,
            "edges": len(chosen),
            "by_relation": dict(Counter(p["relation"] for p in chosen).most_common()),
            "top_targets": Counter(p["tail"] for p in chosen).most_common(5),
        }
    (ROOT / "results/graph/predicted_rules_v1.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("tasks", "predicted", "validation_precision")}))
    print(json.dumps({k: v["edges"] for k, v in report["layers"].items()}))


SHEET = ROOT / "data/graph/predicted_sheet_v2.csv"
SHEET_SIZE = 50


def read_explanations(path: Path) -> dict[tuple[str, str], dict[str, dict]]:
    """AnyBURL's explanation file: for each task, the tails it ranks, each with the best rule that predicts it.
    A candidate line: <X|O> <conf> [rank](n) -> { tail ... } with explanation: <fired>\t<right>\t<conf>\t<rule>;
    O lines group tails that tie. A task line is the task triple alone."""
    out: dict = {}
    task, side = None, None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if line in ("Heads:", "Tails:"):
            side = line[:-1].lower()
        elif " -> { " in line:
            if task and side == "tails" and "with explanation: " in line:
                tails = line.split(" -> { ", 1)[1].split(" }", 1)[0].split()
                fired, right, _, rule = line.split("with explanation: ", 1)[1].split("\t", 3)
                for t in tails:
                    out.setdefault(task, {}).setdefault(
                        t, {"rule": rule, "correct": int(right), "predicted": int(fired)}
                    )
        elif len(line.split()) == 3:
            h, r, _ = line.split()
            task, side = (h, r), None
    return out


def rule_in_words(rule: str, head: str, tail: str, name: dict[str, str]) -> str:
    """A path rule read out for one prediction: 'P131(X,Y) <= P276(X,A), P131(A,Y)' becomes
    '"site" location some A, some A located in ... "district" => "site" located in ... "district"'."""
    from src.graph.core_graph import RELATIONS

    def term(v: str) -> str:
        v = {"X": head, "Y": tail}.get(v, v)
        return f"some {v}" if len(v) == 1 else f'"{name.get(v, v)}"'  # AnyBURL variables are single letters

    def atom(a: str) -> str:
        rel, args = a.strip().rstrip(")").split("(", 1)
        x, y = args.split(",")
        return f"{term(x)} {RELATIONS.get(rel, 'is about' if rel == 'about' else rel)} {term(y)}"

    conclusion, _, body = rule.partition(" <= ")
    premises = [atom(a) for a in body.split("), ")] if body else []
    return (", ".join(premises) or "always") + " => " + atom(conclusion)


def sheet() -> None:
    from src.graph.link_prediction import entity_tiers
    from src.graph_retrieval.kge import labels

    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists; it may hold the author's decisions")
    loosest = f"predicted_rules_c{round(min(THRESHOLDS) * 100):02d}"
    with gzip.open(ROOT / f"data/graph/{loosest}_v1/edges.tsv.gz", "rt", encoding="utf-8") as f:
        edges = list(csv.DictReader(f, delimiter="\t"))
    tiers = entity_tiers({e["source"] for e in edges})
    rows = [e for e in edges if tiers.get(e["source"]) == "sparse"][:SHEET_SIZE]  # already by confidence
    folder = WORK / "full"
    snapshot = json.loads((OUT / "grid_anyburl.json").read_text())["anyburl"]["chosen"]["snapshot_seconds"]
    (folder / "sheet_tasks.txt").write_text("".join(f"{e['source']}\t{e['relation']}\t{e['source']}\n" for e in rows))
    conf = properties(
        folder / "sheet.properties",
        {
            "PATH_TRAINING": folder / "train.txt",
            "PATH_VALID": folder / "valid.txt",
            "PATH_TEST": folder / "sheet_tasks.txt",
            "PATH_RULES": folder / f"rules-{snapshot}",
            "PATH_OUTPUT": folder / "sheet_pred",
            "PATH_EXPLANATION": folder / "sheet_explanations",
            "TOP_K_OUTPUT": 20,
            "WORKER_THREADS": THREADS,
        },
    )
    subprocess.run([java(), "-Xmx6G", "-cp", str(JAR), "de.unima.ki.anyburl.Apply", str(conf)], check=True)
    why = read_explanations(folder / "sheet_explanations")
    name = labels()
    with open(SHEET, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "row",
                "head",
                "head_label",
                "relation",
                "tail",
                "tail_label",
                "confidence",
                "rule",
                "rule_right_of_fired",
                "rule_in_words",
                "head_url",
                "tail_url",
                "decision",
                "source",
                "note",
            ]
        )
        for i, e in enumerate(rows, 1):
            h, r, t = e["source"], e["relation"], e["target"]
            x = why.get((h, r), {}).get(t, {})
            words = rule_in_words(x["rule"], h, t, name) if x else ""
            w.writerow(
                [
                    f"r{i:03d}",
                    h,
                    name.get(h, ""),
                    r,
                    t,
                    name.get(t, ""),
                    e["probability"],
                    x.get("rule", ""),
                    f"{x['correct']}/{x['predicted']}" if x else "",
                    words,
                    f"https://www.wikidata.org/wiki/{h}",
                    f"https://www.wikidata.org/wiki/{t}",
                    "",
                    "",
                    "",
                ]
            )
    print(f"wrote {SHEET} ({len(rows)} rows, {sum(1 for e in rows if (e['source'], e['relation']) in why)} explained)")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("run", "layer", "sheet"))
    p.add_argument("--min-confidence", nargs="*", type=float, default=list(THRESHOLDS))
    a = p.parse_args()
    if a.step == "run":
        run()
    elif a.step == "sheet":
        sheet()
    else:
        layer(a.min_confidence)


if __name__ == "__main__":
    main()
