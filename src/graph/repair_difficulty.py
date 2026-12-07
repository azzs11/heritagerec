"""Which flagged violations are real errors? Cheap features of a violation against the author's review, and how much
a better ordering would have found within the same budget (post hoc and exploratory; decision 0048).

The 50 rows of the budget sheet (`data/graph/repair_sheet_v1.csv`, constraints C3 and C5) carry the author's
decision; a real error is "repair" or "drop". For each row, label-free features of the entities it names:

    topological  degree, documents touched, one- and two-hop neighbourhood sizes, neighbourhood overlap (Jaccard),
                 a shared parent (P131 or P361), shortest path between the entities (all on the raw core graph,
                 where the constraints were checked)
    semantic     English label similarity, gazetteer types agreeing, English descriptions, Hindi or Kannada labels,
                 statement and sitelink counts (one fetch of the named entities, saved untouched under
                 data/raw/repair_difficulty_v1/; it postdates the snapshot)
    constraint   whether the row is C5 (known before review, and nearly decisive: every reviewed C5 row was an error)

Rows naming more than two entities use the minimum and maximum over them; overlap and path use the pairs. Two small
models, logistic regression on standardised features and a decision tree of depth 2, are scored by out-of-fold
predictions of repeated stratified 5-fold cross-validation grouped by entity set (rows for the same entities in two
languages stay in one fold). AUC and average precision come with bootstrap intervals over rows. The budget
simulation orders the reviewed rows by documents touched (the order used), by the model's out-of-fold probability,
at random (1,000 shuffles) and by an oracle, and counts real errors and document links within 10 to 50 rows.

Usage:
    uv run python -m src.graph.repair_difficulty
Outputs:
    results/graph/repair_difficulty_v1.json and .md; docs/figures/repair_budget_curve_v1.svg
"""

import csv
import gzip
import json
from collections import defaultdict
from datetime import UTC, datetime
from itertools import combinations

import networkx as nx
import numpy as np
from rapidfuzz import fuzz
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

from src.corpus.wikimedia import ROOT, Wikimedia
from src.graph.link_prediction import commit, read_edges

SHEET = ROOT / "data/graph/repair_sheet_v1.csv"
GAZETTEER = ROOT / "data/gazetteer/gazetteer_v1.jsonl.gz"
RAW = ROOT / "data/raw/repair_difficulty_v1"
OUT = ROOT / "results/graph/repair_difficulty_v1"
FIGURE = ROOT / "docs/figures/repair_budget_curve_v1.svg"
API = "https://www.wikidata.org/w/api.php"
SEED = 20261206
REPEATS = 20
BOOTSTRAP = 2000
SHUFFLES = 1000
BUDGETS = (10, 20, 30, 40, 50)
MAX_PATH = 6  # longer or no path is counted as MAX_PATH + 1
TOPOLOGICAL = [
    "deg_min",
    "deg_max",
    "documents",
    "n1_min",
    "n1_max",
    "n2_min",
    "n2_max",
    "overlap",
    "share_parent",
    "path",
]
SEMANTIC = ["label_similarity", "types_agree", "en_descriptions", "hi_kn_labels", "statements_min", "sitelinks_min"]
FEATURES = TOPOLOGICAL + SEMANTIC + ["is_c5"]


def read_sheet() -> list[dict]:
    rows = list(csv.DictReader(SHEET.open(encoding="utf-8")))
    for r in rows:
        r["ids"] = r["entities"].split()
        r["error"] = int(r["decision"].strip().lower() in ("repair", "drop"))
        r["documents"] = int(r["documents"])
    return rows


def fetch(qids: list[str]) -> dict[str, dict]:
    wm = Wikimedia(RAW, pause=1.0)
    out = {}
    for i in range(0, len(qids), 50):
        params = {"action": "wbgetentities", "ids": "|".join(qids[i : i + 50]), "format": "json",
                  "props": "labels|descriptions|claims|sitelinks", "languages": "en|hi|kn"}  # fmt: skip
        out.update(wm.get_json("repair_entities", API, params).get("entities", {}))
    return out


def gazetteer_types() -> dict[str, str]:
    return {r["qid"]: r["type"] for r in map(json.loads, gzip.open(GAZETTEER, "rt", encoding="utf-8"))}


class Graph:
    def __init__(self, edges):
        self.g = nx.Graph()
        self.parents = defaultdict(set)
        self.edges = defaultdict(int)  # degree counts every edge; the simple graph merges parallel relations
        for s, r, t in edges:
            self.g.add_edge(s, t)
            self.edges[s] += 1
            self.edges[t] += 1
            if r in ("P131", "P361"):
                self.parents[s].add(t)

    def n1(self, q: str) -> set[str]:
        return set(self.g[q]) if q in self.g else set()

    def n2(self, q: str) -> set[str]:
        one = self.n1(q)
        return (one | {m for n in one for m in self.g[n]}) - {q}

    def path(self, a: str, b: str) -> int:
        try:
            return min(nx.shortest_path_length(self.g, a, b), MAX_PATH + 1)
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return MAX_PATH + 1


def jaccard(x: set, y: set) -> float:
    return len(x & y) / len(x | y) if x | y else 0.0


def features(row: dict, graph: Graph, meta: dict[str, dict], types: dict[str, str]) -> dict[str, float]:
    ids = row["ids"]
    deg = [graph.edges[q] for q in ids]
    n1 = [len(graph.n1(q)) for q in ids]
    n2 = [len(graph.n2(q)) for q in ids]
    pairs = list(combinations(ids, 2))
    en = [meta.get(q, {}).get("labels", {}).get("en", {}).get("value", "") for q in ids]
    sims = [fuzz.token_sort_ratio(x, y) / 100 for x, y in combinations(en, 2)]
    kinds = [types.get(q, "") for q in ids]
    statements = [sum(len(v) for v in meta.get(q, {}).get("claims", {}).values()) for q in ids]
    sitelinks = [len(meta.get(q, {}).get("sitelinks", {})) for q in ids]
    return {
        "deg_min": min(deg),
        "deg_max": max(deg),
        "documents": row["documents"],
        "n1_min": min(n1),
        "n1_max": max(n1),
        "n2_min": min(n2),
        "n2_max": max(n2),
        "overlap": float(np.mean([jaccard(graph.n1(a), graph.n1(b)) for a, b in pairs])),
        "share_parent": float(any(graph.parents[a] & graph.parents[b] for a, b in pairs)),
        "path": min(graph.path(a, b) for a, b in pairs),
        "label_similarity": float(np.mean(sims)) if sims else 0.0,
        "types_agree": float(len(set(kinds)) == 1 and kinds[0] != ""),
        "en_descriptions": sum(bool(meta.get(q, {}).get("descriptions", {}).get("en")) for q in ids) / len(ids),
        "hi_kn_labels": sum(any(k in meta.get(q, {}).get("labels", {}) for k in ("hi", "kn")) for q in ids) / len(ids),
        "statements_min": min(statements),
        "sitelinks_min": min(sitelinks),
        "is_c5": float(row["constraint"] == "C5"),
    }


def models() -> dict:
    return {
        "logistic": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)),
        "tree": lambda: DecisionTreeClassifier(max_depth=2, random_state=SEED),
    }


def out_of_fold(make, X: np.ndarray, y: np.ndarray, groups: list[str], repeats: int = REPEATS) -> np.ndarray:
    """Mean out-of-fold probability over repeated stratified 5-fold splits grouped by entity set."""
    total, counts = np.zeros(len(y)), np.zeros(len(y))
    for rep in range(repeats):
        folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + rep)
        for train, test in folds.split(X, y, groups):
            model = make().fit(X[train], y[train])
            total[test] += model.predict_proba(X[test])[:, 1]
            counts[test] += 1
    return total / counts


def bootstrap_scores(y: np.ndarray, score: np.ndarray, n: int = BOOTSTRAP) -> dict:
    rng = np.random.default_rng(SEED)
    out = {"auc": [], "ap": []}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i])) < 2:
            continue
        out["auc"].append(roc_auc_score(y[i], score[i]))
        out["ap"].append(average_precision_score(y[i], score[i]))
    return {
        "auc": round(float(roc_auc_score(y, score)), 3),
        "auc_ci": [round(float(x), 3) for x in np.percentile(out["auc"], [2.5, 97.5])],
        "ap": round(float(average_precision_score(y, score)), 3),
        "ap_ci": [round(float(x), 3) for x in np.percentile(out["ap"], [2.5, 97.5])],
    }


def coefficient_intervals(X: np.ndarray, y: np.ndarray, n: int = BOOTSTRAP) -> dict:
    """Standardised logistic coefficients on all rows, with percentile intervals over bootstrap refits."""
    fit = models()["logistic"]().fit(X, y)
    point = fit[-1].coef_[0]
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i])) == 2:
            draws.append(models()["logistic"]().fit(X[i], y[i])[-1].coef_[0])
    lo, hi = np.percentile(np.array(draws), [2.5, 97.5], axis=0)
    return {f: {"coef": round(float(c), 3), "ci": [round(float(a), 3), round(float(b), 3)]}
            for f, c, a, b in zip(FEATURES, point, lo, hi)}  # fmt: skip


def budget_curve(order: list[int], y: np.ndarray, docs: np.ndarray) -> dict[int, dict]:
    return {k: {"errors": int(y[order[:k]].sum()), "documents": int(docs[order[:k]].sum())} for k in BUDGETS}


def simulate(y: np.ndarray, docs: np.ndarray, prob: np.ndarray, ids: list[str]) -> dict:
    n = len(y)
    by_docs = sorted(range(n), key=lambda i: (-docs[i], ids[i]))
    by_model = sorted(range(n), key=lambda i: (-prob[i], -docs[i], ids[i]))
    oracle = sorted(range(n), key=lambda i: (-y[i], -docs[i], ids[i]))
    rng = np.random.default_rng(SEED)
    shuffles = [budget_curve(list(rng.permutation(n)), y, docs) for _ in range(SHUFFLES)]
    random = {
        k: {m: {"mean": round(float(np.mean([s[k][m] for s in shuffles])), 2),
                "ci": [float(x) for x in np.percentile([s[k][m] for s in shuffles], [2.5, 97.5])]}
            for m in ("errors", "documents")}
        for k in BUDGETS if k <= n
    }  # fmt: skip
    return {
        "documents_touched": budget_curve(by_docs, y, docs),
        "model": budget_curve(by_model, y, docs),
        "random": random,
        "oracle": budget_curve(oracle, y, docs),
    }


def plot(sim: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 4))
    ks = list(BUDGETS)
    lo = [sim["random"][k]["errors"]["ci"][0] for k in ks]
    hi = [sim["random"][k]["errors"]["ci"][1] for k in ks]
    ax.fill_between(ks, lo, hi, color="#cccccc", label="random, 95% of shuffles")
    ax.plot(ks, [sim["random"][k]["errors"]["mean"] for k in ks], color="#888888", ls="--", label="random, mean")
    ax.plot(
        ks,
        [sim["documents_touched"][k]["errors"] for k in ks],
        marker="o",
        color="#1f5fa8",
        label="documents touched (used)",
    )
    ax.plot(ks, [sim["model"][k]["errors"] for k in ks], marker="s", color="#c2571a", label="model (out-of-fold)")
    ax.plot(ks, [sim["oracle"][k]["errors"] for k in ks], color="#2a8a4a", ls=":", label="oracle")
    ax.set_xlabel("rows reviewed")
    ax.set_ylabel("real errors found")
    ax.set_title("Repair budget: errors found by ordering (post hoc, exploratory)", fontsize=9)
    ax.legend(fontsize=7, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE, format="svg", metadata={"Date": None})
    plt.close(fig)


def main() -> None:
    rows = read_sheet()
    qids = sorted({q for r in rows for q in r["ids"]})
    meta = fetch(qids)
    graph = Graph(read_edges(repairs=False))
    types = gazetteer_types()
    feats = [features(r, graph, meta, types) for r in rows]
    X = np.array([[f[k] for k in FEATURES] for f in feats], dtype=float)
    y = np.array([r["error"] for r in rows])
    docs = np.array([r["documents"] for r in rows])
    groups = [" ".join(sorted(r["ids"])) for r in rows]
    ids = [r["id"] for r in rows]
    scores = {name: out_of_fold(make, X, y, groups) for name, make in models().items()}
    discrimination = {name: bootstrap_scores(y, s) for name, s in scores.items()}
    discrimination["documents_touched"] = bootstrap_scores(y, docs.astype(float))
    discrimination["constraint_only"] = bootstrap_scores(y, X[:, FEATURES.index("is_c5")])
    # Without the constraint: do the other features find the C3 errors?
    c3 = np.array([r["constraint"] == "C3" for r in rows])
    no_c = [i for i, f in enumerate(FEATURES) if f != "is_c5"]
    c3_prob = out_of_fold(models()["logistic"], X[c3][:, no_c], y[c3], [g for g, k in zip(groups, c3) if k])
    discrimination["logistic_c3_only"] = bootstrap_scores(y[c3], c3_prob)
    discrimination["documents_touched_c3_only"] = bootstrap_scores(y[c3], docs[c3].astype(float))
    best = max(models(), key=lambda m: discrimination[m]["auc"])
    sim = simulate(y, docs, scores[best], ids)
    tree = models()["tree"]().fit(X, y)
    ranked = sorted(range(len(rows)), key=lambda i: -scores[best][i])
    example = lambda i: {"row": ids[i], "constraint": rows[i]["constraint"], "entities": rows[i]["ids"],  # noqa: E731
                         "labels": rows[i]["english_labels"], "decision": rows[i]["decision"],
                         "probability": round(float(scores[best][i]), 3), "documents": int(docs[i])}  # fmt: skip
    payload = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "decision": "0048",
        "exploratory": True,
        "rows": len(rows),
        "real_errors": int(y.sum()),
        "entity_sets": len(set(groups)),
        "by_constraint": {
            c: {
                "rows": int(sum(r["constraint"] == c for r in rows)),
                "errors": int(sum(r["error"] for r in rows if r["constraint"] == c)),
            }
            for c in ("C3", "C5")
        },  # fmt: skip
        "settings": {
            "cv": f"stratified 5-fold grouped by entity set, {REPEATS} repeats",
            "bootstrap": BOOTSTRAP,
            "shuffles": SHUFFLES,
            "seed": SEED,
            "logistic_C": 1.0,
            "tree_depth": 2,
        },  # fmt: skip
        "fetched_entities": len(meta),
        "features": {r["id"]: f for r, f in zip(rows, feats)},
        "discrimination": discrimination,
        "budget_model": best,
        "budget": sim,
        "coefficients": coefficient_intervals(X, y),
        "tree": export_text(tree, feature_names=FEATURES),
        "examples": {"highest": [example(i) for i in ranked[:3]], "lowest": [example(i) for i in ranked[-3:]]},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.with_suffix(".json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    plot(sim)
    OUT.with_suffix(".md").write_text(render(payload))
    print(f"wrote {OUT.with_suffix('.md')}")


def ci(x: list) -> str:
    return f"[{x[0]:.2f}, {x[1]:.2f}]"


def render(p: dict) -> str:
    d, b = p["discrimination"], p["budget"]
    names = {"logistic": "Logistic regression (all features)", "tree": "Decision tree, depth 2 (all features)",
             "documents_touched": "Documents touched (the order used)", "constraint_only": "Constraint only (C5 or not)",
             "logistic_c3_only": "Logistic regression, C3 rows only, without the constraint",
             "documents_touched_c3_only": "Documents touched, C3 rows only"}  # fmt: skip
    lines = [
        "# Which flagged violations are real errors? (repair difficulty)",
        "",
        "**Post hoc and exploratory; outside the frozen analysis plan.**",
        "",
        f"Generated {p['generated'][:10]} at commit `{p['commit'][:7]}` by `src/graph/repair_difficulty.py` "
        "(decision 0048); do not edit by hand.",
        "",
        f"The sample is small: {p['rows']} reviewed rows ({p['entity_sets']} entity sets), {p['real_errors']} real "
        f"errors, one reviewer. C3: {p['by_constraint']['C3']['errors']} errors in {p['by_constraint']['C3']['rows']} "
        f"rows; C5: {p['by_constraint']['C5']['errors']} in {p['by_constraint']['C5']['rows']}. Every interval below "
        "is wide for that reason. Probabilities are out-of-fold (" + p["settings"]["cv"] + ").",
        "",
        "## Can cheap features tell real errors apart?",
        "",
        "| Score | AUC [95% CI] | Average precision [95% CI] |",
        "| --- | --- | --- |",
    ]
    for k, v in d.items():
        lines.append(f"| {names[k]} | {v['auc']:.2f} {ci(v['auc_ci'])} | {v['ap']:.2f} {ci(v['ap_ci'])} |")
    lines += ["", f"## Errors found within a budget (ordering by the {p['budget_model']} model)", "",
              "| Rows | Documents touched | Model | Random, mean [95%] | Oracle | Documents covered: used / model |",
              "| --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for k in BUDGETS:
        r = b["random"][k]["errors"]
        lines.append(
            f"| {k} | {b['documents_touched'][k]['errors']} | {b['model'][k]['errors']} | {r['mean']:.1f} "
            f"[{r['ci'][0]:.0f}, {r['ci'][1]:.0f}] | {b['oracle'][k]['errors']} | "
            f"{b['documents_touched'][k]['documents']} / {b['model'][k]['documents']} |"
        )
    lines += ["", "![Errors found against budget](../../docs/figures/repair_budget_curve_v1.svg)", "",
              "At 50 rows every ordering has reviewed the same rows, so the counts meet; the question is how early "
              "the errors come.", "", "## Which features carry the signal", "",
              "Standardised logistic coefficients fitted on all rows, with bootstrap intervals (positive: more "
              "likely a real error).", "", "| Feature | Coefficient [95% CI] |", "| --- | --- |"]  # fmt: skip
    constant = [f for f in FEATURES if len({row[f] for row in p["features"].values()}) == 1]
    for f, v in sorted(p["coefficients"].items(), key=lambda x: -abs(x[1]["coef"])):
        if f not in constant:
            lines.append(f"| {f} | {v['coef']:+.2f} {ci(v['ci'])} |")
    if constant:
        lines += ["", f"Constant across the rows, so uninformative here: {', '.join(constant)}."]
    lines += ["", "Decision tree (depth 2, all rows):", "", "```", p["tree"].rstrip(), "```", "",
              "## Worked examples", "", "| Rank | Row | Constraint | Entities | Labels | Decision | Probability |",
              "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for kind in ("highest", "lowest"):
        for e in p["examples"][kind]:
            lines.append(f"| {kind} | {e['row']} | {e['constraint']} | {' '.join(e['entities'])} | {e['labels'].replace('|', '/')} | "
                         f"{e['decision']} | {e['probability']:.2f} |")  # fmt: skip
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
