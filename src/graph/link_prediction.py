"""Link prediction on the core graph, Phase A of decision 0047: can the graph's own structure recover held-out
Wikidata facts, which methods do it best, and is it worse for sparsely described entities?

Post hoc and exploratory (decision 0047; analysis plan Section 8). No queries and no relevance labels are used.

    split      the typed Wikidata relations between entities (P131, P361, ...) split 80/10/10 by a fixed seed;
               `about` and `in_period` edges always stay in training. Every training edge between the two nodes
               of a held-out triple is removed (any relation, either direction), so an inverse or near-duplicate
               cannot give the answer away. A held-out triple that would leave a node with no training edge goes
               back to training.
    baselines  per-relation popularity, and Adamic-Adar on the undirected training graph (ties broken by
               popularity): the floor a learned model has to beat
    train      TransE, DistMult, ComplEx, RotatE (PyKEEN): a fixed grid chosen by validation MRR, then the chosen
               setting with 5 seeds
    report     MRR and Hits@1/3/10 on test, overall, per relation and per coverage tier of the anchor entity

Every method is ranked by the same function: head and tail prediction against every training node except the
anchor itself, filtered (other true answers anywhere in the graph removed), realistic rank for ties (the mean of
the optimistic and pessimistic rank, Berrendorf et al. 2020). The metrics are PyKEEN's metric classes.

Usage:
    uv run python -m src.graph.link_prediction split
    uv run python -m src.graph.link_prediction baselines
    uv run python -m src.graph.link_prediction train [--models rotate complex ...]
    uv run python -m src.graph.link_prediction report
Outputs:
    data/graph/link_prediction_v1/{train,valid,test}.tsv     the split (head, relation, tail)
    results/graph/link_prediction_v1/                         ranks, grid, and link_prediction_v1.json / .md
"""

import argparse
import csv
import gzip
import json
import os
import random
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import numpy as np
import torch
from scipy import sparse

from src.corpus.wikimedia import ROOT
from src.graph_retrieval.ppr import EDGES, dropped_edges

SPLIT_DIR = ROOT / "data/graph/link_prediction_v1"
OUT = ROOT / "results/graph/link_prediction_v1"
CONTEXT_RELATIONS = ("about", "in_period")  # always training: they are linking and dating, not completion
SPLIT_SEED = 47
SHARES = (0.8, 0.1, 0.1)
MODELS = ("transe", "distmult", "complex", "rotate")
GRID = [{"embedding_dim": d, "lr": lr} for d in (64, 128) for lr in (0.001, 0.01)]
FINAL_SEEDS = (0, 1, 2, 3, 4)
MAX_EPOCHS = 100
LOSS = dict.fromkeys(
    MODELS, "nssa"
)  # one rule for every model; softplus collapsed DistMult to near-random on validation
NEGATIVES = 32
# Protocol v2 (0047 addendum, 6 Dec): v1 trained the bilinear models (DistMult, ComplEx) with a margin loss built for
# distance models and no regulariser, and ComplEx never left random level on 3 of 5 seeds. v2 trains them as Lacroix
# et al. (2018) and Ruffinelli et al. (2020) do: 1-vs-all cross-entropy over every node, reciprocal relations, N3.
# TransE and RotatE keep negative sampling with self-adversarial loss, the setting they were published with.
BILINEAR = ("distmult", "complex")
V2_TRIALS = 8  # the same sampled settings for every model, so no model gets a larger search
V2_SPACE = {"embedding_dim": (128, 256, 512), "lr": (0.0005, 0.001, 0.003, 0.01), "n3": (0.0, 1e-4, 1e-3, 1e-2)}
V2_MAX_EPOCHS = 200
V2_INIT_STD = 1e-3  # PyKEEN starts ComplEx at std 1, which saturates the softmax over 24k nodes (MRR stays random)
V2_PATIENCE = 5  # checks of five epochs; v1's three cut runs off on a loss plateau they would have left
V2_BATCH = 256
EVAL_BATCH = 32  # every node is scored for each triple; larger batches push the laptop into swap
torch.set_num_threads(
    int(os.environ.get("LP_THREADS", "4"))
)  # all ten cores spin in OpenMP reductions and slow training down
TIERS = ("sparse", "middle", "rich", "untiered")

Triple = tuple[str, str, str]


# ---------------------------------------------------------------- split


def read_edges(path: Path = EDGES, repairs: bool = True) -> list[Triple]:
    """The core graph's edges as (source, relation, target), with the author's repairs (decision 0043)."""
    drops = dropped_edges() if repairs else set()
    out = set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        next(f)
        for line in f:
            s, r, t, *_ = line.rstrip("\n").split("\t")
            if s != t and not (r == "P131" and (s, t) in drops):
                out.add((s, r, t))
    return sorted(out)


def pair(t: Triple) -> tuple[str, str]:
    return (min(t[0], t[2]), max(t[0], t[2]))


def split(edges: list[Triple], seed: int = SPLIT_SEED, shares=SHARES) -> dict:
    """Train, valid and test triples, the context edges, and what the leakage rule removed."""
    typed = [e for e in edges if e[1] not in CONTEXT_RELATIONS]
    context = [e for e in edges if e[1] in CONTEXT_RELATIONS]
    order = typed[:]
    random.Random(seed).shuffle(order)
    n_valid, n_test = round(len(order) * shares[1]), round(len(order) * shares[2])
    held = {"valid": order[:n_valid], "test": order[n_valid : n_valid + n_test]}
    returned = 0
    while True:
        held_pairs = {pair(t) for part in held.values() for t in part}
        training = [e for e in edges if pair(e) not in held_pairs]
        degree = Counter(n for e in training for n in (e[0], e[2]))
        stranded = {k: [t for t in v if degree[t[0]] == 0 or degree[t[2]] == 0] for k, v in held.items()}
        if not any(stranded.values()):
            break
        # Return one stranded triple per pass: returning it restores its pair's edges, which may un-strand others.
        k = next(k for k in ("test", "valid") if stranded[k])
        held[k].remove(stranded[k][0])
        returned += 1
    held_pairs = {pair(t) for part in held.values() for t in part}
    train_typed = [e for e in typed if pair(e) not in held_pairs]
    removed = [e for e in edges if pair(e) in held_pairs and e not in held["valid"] and e not in held["test"]]
    return {
        "train": sorted(train_typed),
        "context": sorted(e for e in context if pair(e) not in held_pairs),
        "valid": sorted(held["valid"]),
        "test": sorted(held["test"]),
        "leak_removed": sorted(removed),
        "returned_to_train": returned,
    }


def write_split(parts: dict) -> None:
    SPLIT_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("train", "valid", "test"):
        rows = parts[name] + (parts["context"] if name == "train" else [])
        with open(SPLIT_DIR / f"{name}.tsv", "w", encoding="utf-8") as f:
            f.write("head\trelation\ttail\n")
            for h, r, t in sorted(rows):
                f.write(f"{h}\t{r}\t{t}\n")
    report = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "seed": SPLIT_SEED,
        "shares": SHARES,
        "typed_train": len(parts["train"]),
        "context_train": len(parts["context"]),
        "valid": len(parts["valid"]),
        "test": len(parts["test"]),
        "leak_removed": len(parts["leak_removed"]),
        "leak_removed_by_relation": dict(Counter(e[1] for e in parts["leak_removed"]).most_common()),
        "returned_to_train": parts["returned_to_train"],
        "test_by_relation": dict(Counter(e[1] for e in parts["test"]).most_common()),
    }
    (SPLIT_DIR / "split.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


def read_split(name: str) -> list[Triple]:
    with open(SPLIT_DIR / f"{name}.tsv", encoding="utf-8") as f:
        next(f)
        return [tuple(line.rstrip("\n").split("\t")) for line in f if line.strip()]  # type: ignore[misc]


# ---------------------------------------------------------------- ranking


def realistic_rank(scores: np.ndarray, true_index: int, exclude: np.ndarray) -> float:
    """Rank of the true answer among the candidates not excluded; ties count half (Berrendorf et al. 2020)."""
    s = scores.astype(np.float64)
    target = s[true_index]
    keep = np.ones(len(s), dtype=bool)
    keep[exclude] = False
    keep[true_index] = False
    rest = s[keep]
    return float((rest > target).sum() + (rest == target).sum() / 2 + 1)


class Ranker:
    """Shared ranking for every method: node ids, and the true answers to filter for each (anchor, relation)."""

    def __init__(self, nodes: list[str], known: list[Triple]):
        self.nodes = nodes
        self.index = {n: i for i, n in enumerate(nodes)}
        self.tails: dict[tuple[str, str], set[int]] = defaultdict(set)
        self.heads: dict[tuple[str, str], set[int]] = defaultdict(set)
        for h, r, t in known:
            if h in self.index and t in self.index:
                self.tails[(h, r)].add(self.index[t])
                self.heads[(r, t)].add(self.index[h])

    def rank(self, scores: np.ndarray, triple: Triple, side: str) -> float:
        h, r, t = triple
        if side == "tail":
            true, anchor, others = self.index[t], self.index[h], self.tails[(h, r)]
        else:
            true, anchor, others = self.index[h], self.index[t], self.heads[(r, t)]
        exclude = np.fromiter(others | {anchor}, dtype=np.int64)
        return realistic_rank(scores, true, exclude)


def metrics(ranks: list[float]) -> dict:
    from pykeen.metrics.ranking import HitsAtK, InverseHarmonicMeanRank

    r = np.asarray(ranks, dtype=np.float64)
    if not len(r):
        return {"n": 0}
    return {
        "n": len(r),
        "mrr": round(float(InverseHarmonicMeanRank()(r)), 4),
        **{f"hits@{k}": round(float(HitsAtK(k=k)(r)), 4) for k in (1, 3, 10)},
    }


# ---------------------------------------------------------------- baselines


class Heuristics:
    """Per-relation popularity, and Adamic-Adar on the undirected training graph with popularity breaking ties."""

    def __init__(self, nodes: list[str], train: list[Triple]):
        self.index = {n: i for i, n in enumerate(nodes)}
        n = len(nodes)
        self.tail_pop: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n))
        self.head_pop: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n))
        pairs = set()
        for h, r, t in train:
            self.tail_pop[r][self.index[t]] += 1
            self.head_pop[r][self.index[h]] += 1
            pairs.add(pair((h, r, t)))
        rows = [self.index[a] for a, b in pairs] + [self.index[b] for a, b in pairs]
        cols = [self.index[b] for a, b in pairs] + [self.index[a] for a, b in pairs]
        self.adjacency = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
        degree = np.asarray(self.adjacency.sum(axis=1)).ravel()
        weight = np.where(degree > 1, 1.0 / np.log(np.maximum(degree, 2)), 0.0)
        self.weighted = sparse.diags(weight) @ self.adjacency  # row z weighted by 1 / log(deg z)

    def popularity(self, triple: Triple, side: str) -> np.ndarray:
        h, r, t = triple
        return self.tail_pop[r] if side == "tail" else self.head_pop[r]

    def adamic_adar(self, triple: Triple, side: str) -> np.ndarray:
        h, r, t = triple
        anchor = self.index[h] if side == "tail" else self.index[t]
        aa = np.asarray((self.adjacency[anchor] @ self.weighted).todense()).ravel()
        pop = self.popularity(triple, side)
        # The smallest non-zero Adamic-Adar term is 1 / log(max degree) > 0.1, so this never reorders unequal scores.
        return aa + 1e-3 * pop / (pop.max() + 1)


# ---------------------------------------------------------------- embeddings


def factories(nodes: list[str], train: list[Triple], valid: list[Triple]):
    from pykeen.triples import TriplesFactory

    relations = sorted({r for _, r, _ in train})
    entity_to_id = {n: i for i, n in enumerate(nodes)}
    relation_to_id = {r: i for i, r in enumerate(relations)}
    tf = TriplesFactory.from_labeled_triples(
        np.array(train, dtype=str),
        create_inverse_triples=True,  # reciprocal relations, so head prediction is trained too (Lacroix et al. 2018)
        entity_to_id=entity_to_id,
        relation_to_id=relation_to_id,
    )
    vf = TriplesFactory.from_labeled_triples(
        np.array(valid, dtype=str),
        create_inverse_triples=True,
        entity_to_id=entity_to_id,
        relation_to_id=relation_to_id,
    )
    return tf, vf


def train_model(model: str, config: dict, seed: int, tf, vf, max_epochs: int = MAX_EPOCHS, protocol: str = "v1"):
    """One model, trained with negative sampling and self-adversarial loss (Sun et al. 2019) for every model.
    Scoring every node for every training triple (1-vs-all) needs gigabytes per batch here, more than a 16 GB
    laptop has spare. Stopped early on validation MRR (realistic rank)."""
    from pykeen.pipeline import pipeline

    model_kwargs: dict = {}
    if protocol == "v2" and model in BILINEAR:
        kwargs = dict(
            loss="crossentropy",
            training_loop="lcwa",
            regularizer="lp" if config.get("n3") else None,
            regularizer_kwargs={"p": 3.0, "weight": config["n3"]} if config.get("n3") else None,
        )
        batch, max_epochs = V2_BATCH, V2_MAX_EPOCHS
        init = partial(torch.nn.init.normal_, std=V2_INIT_STD)  # as in Lacroix et al.'s reference code
        model_kwargs = {"entity_initializer": init, "relation_initializer": init}
    else:
        kwargs = dict(
            loss=LOSS[model],
            training_loop="slcwa",
            negative_sampler="basic",
            negative_sampler_kwargs={"num_negs_per_pos": NEGATIVES},
        )
        batch = 512
        max_epochs = V2_MAX_EPOCHS if protocol == "v2" else max_epochs
    result = pipeline(
        training=tf,
        validation=vf,
        testing=vf,  # never used for reporting: test is ranked by Ranker below
        model=model,
        model_kwargs={"embedding_dim": config["embedding_dim"], **model_kwargs},
        **kwargs,
        optimizer="adam",
        optimizer_kwargs={"lr": config["lr"]},
        training_kwargs={"num_epochs": max_epochs, "batch_size": batch},
        stopper="early",
        stopper_kwargs={
            "frequency": 5,
            "patience": V2_PATIENCE if protocol == "v2" else 3,
            "metric": "both.realistic.inverse_harmonic_mean_rank",
            "relative_delta": 0.002,
        },
        evaluation_kwargs={"batch_size": EVAL_BATCH},
        random_seed=seed,
        device="cpu",
        use_tqdm=False,
    )
    # The stopper restores the weights of the best validation epoch; that epoch is what a full-graph run repeats.
    return result.model, int(result.stopper.best_epoch or len(result.losses))


def model_scores(model, tf, triples: list[Triple], side: str, batch: int = EVAL_BATCH) -> list[np.ndarray]:
    """Scores of every node. predict_t/predict_h map relation ids to the model's own ids (with inverse triples,
    score_t/score_h take internal ids and silently score the wrong relation)."""
    import torch

    e, r = tf.entity_to_id, tf.relation_to_id
    out = []
    model.eval()
    with torch.no_grad():
        for i in range(0, len(triples), batch):
            chunk = triples[i : i + batch]
            if side == "tail":
                ids = torch.tensor([[e[h], r[rel]] for h, rel, _ in chunk], dtype=torch.long)
                s = model.predict_t(ids)
            else:
                ids = torch.tensor([[r[rel], e[t]] for _, rel, t in chunk], dtype=torch.long)
                s = model.predict_h(ids)
            out.extend(s.cpu().numpy())
    return out


# ---------------------------------------------------------------- shared


def commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        return ""


def setup() -> tuple[list[str], list[Triple], list[Triple], list[Triple], Ranker]:
    train, valid, test = read_split("train"), read_split("valid"), read_split("test")
    nodes = sorted({n for h, _, t in train for n in (h, t)})
    ranker = Ranker(nodes, read_edges())  # filter against every edge of the graph
    return nodes, train, valid, test, ranker


def rank_rows(method: str, seed: int, triples: list[Triple], ranks: dict[str, list[float]]) -> list[list]:
    return [
        [method, seed, h, r, t, side, ranks[side][i]]
        for side in ("tail", "head")
        for i, (h, r, t) in enumerate(triples)
    ]


def write_ranks(name: str, rows: list[list]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT / f"ranks_{name}.tsv.gz", "wt", encoding="utf-8") as f:
        f.write("method\tseed\thead\trelation\ttail\tside\trank\n")
        for row in rows:
            f.write("\t".join(map(str, row)) + "\n")


def run_baselines() -> None:
    nodes, train, _, test, ranker = setup()
    heur = Heuristics(nodes, train)
    rows = []
    for method in ("popularity", "adamic_adar"):
        score = getattr(heur, method)
        ranks = {side: [ranker.rank(score(t, side), t, side) for t in test] for side in ("tail", "head")}
        rows += rank_rows(method, 0, test, ranks)
        print(method, metrics(ranks["tail"] + ranks["head"]))
    write_ranks("baselines", rows)


def evaluate_model(model, tf, triples: list[Triple], ranker: Ranker) -> dict[str, list[float]]:
    out = {}
    for side in ("tail", "head"):
        scores = model_scores(model, tf, triples, side)
        out[side] = [ranker.rank(np.asarray(s), t, side) for s, t in zip(scores, triples)]
    return out


def v2_grid(model: str) -> list[dict]:
    """V2_TRIALS settings drawn once with a fixed seed; N3 applies to the bilinear models only."""
    rng = random.Random(SPLIT_SEED)
    trials = [{k: rng.choice(v) for k, v in V2_SPACE.items()} for _ in range(V2_TRIALS)]
    if model not in BILINEAR:
        trials = [{k: v for k, v in t.items() if k != "n3"} for t in trials]
    return trials


def run_training(models: tuple[str, ...], protocol: str = "v1", grid_name: str = "grid.json") -> None:
    nodes, train, valid, test, ranker = setup()
    tf, vf = factories(nodes, train, valid)
    OUT.mkdir(parents=True, exist_ok=True)
    grid_path = OUT / grid_name  # parallel runs each write their own grid*.json; report merges them
    done: dict = {}
    for path in OUT.glob("grid*.json"):
        done.update(json.loads(path.read_text()))
    for model in models:
        name = model if protocol == "v1" else f"{model}_{protocol}"
        if name in done:
            continue  # finished in an earlier run
        trials = []
        for config in GRID if protocol == "v1" else v2_grid(model):
            m, epochs = train_model(model, config, FINAL_SEEDS[0], tf, vf, protocol=protocol)
            ranks = evaluate_model(m, tf, valid, ranker)
            trials.append({**config, "epochs": epochs, "valid": metrics(ranks["tail"] + ranks["head"])})
            print(name, trials[-1], flush=True)
        best = max(trials, key=lambda x: (x["valid"]["mrr"], -x["embedding_dim"]))
        config = {k: v for k, v in best.items() if k not in ("epochs", "valid")}
        rows = []
        finals = []
        for seed in FINAL_SEEDS:
            m, epochs = train_model(model, config, seed, tf, vf, protocol=protocol)
            ranks = evaluate_model(m, tf, test, ranker)
            rows += rank_rows(name, seed, test, ranks)
            finals.append({"seed": seed, "epochs": epochs, "test": metrics(ranks["tail"] + ranks["head"])})
            print(name, finals[-1], flush=True)
        write_ranks(name, rows)
        grid = json.loads(grid_path.read_text()) if grid_path.exists() else {}
        grid[name] = {"protocol": protocol, "grid": trials, "chosen": config, "finals": finals}
        grid_path.write_text(json.dumps(grid, indent=2) + "\n")


# ---------------------------------------------------------------- report


def entity_tiers(qids: set[str]) -> dict[str, str]:
    """Provisional coverage tiers (src/queries/tiers.py) of the document entities among these; the rest untiered.
    Reads the saved responses only; it never fetches."""
    from src.corpus.wikimedia import Wikimedia
    from src.queries.tiers import RAW, Tiers, document_entities, fetch, saved_statements

    docs = document_entities()
    wm = Wikimedia(RAW, pause=1.0)
    sitelinks = {q: len(e.get("sitelinks", {})) for q, e in fetch(wm, docs, "sitelinks").items() if "missing" not in e}
    if wm.fetched:
        raise SystemExit(f"the tier responses were not all saved ({wm.fetched} fetched); expected none")
    statements = saved_statements()
    tiers = Tiers({q: statements[q] for q in docs if q in statements}, sitelinks)
    return {
        q: tiers.tier(statements[q], sitelinks[q]) if q in statements and q in sitelinks else "untiered" for q in qids
    }


def read_ranks() -> list[dict]:
    rows = []
    for path in sorted(OUT.glob("ranks_*.tsv.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                r["seed"], r["rank"] = int(r["seed"]), float(r["rank"])
                rows.append(r)
    return rows


def summarise(values: list[dict]) -> dict:
    """Mean over seeds of each metric, with the lowest and highest seed."""
    keys = [k for k in values[0] if k != "n"]
    out = {"n": values[0]["n"], "seeds": len(values)}
    for k in keys:
        xs = [v[k] for v in values]
        out[k] = round(sum(xs) / len(xs), 4)
        if len(xs) > 1:
            out[f"{k}_range"] = [min(xs), max(xs)]
    return out


def report() -> None:
    rows = read_ranks()
    if not rows:
        raise SystemExit("no ranks yet: run baselines and train first")
    anchors = {r["head"] if r["side"] == "tail" else r["tail"] for r in rows}
    tier = entity_tiers(anchors)
    methods = list(dict.fromkeys(r["method"] for r in rows))
    by = defaultdict(list)
    for r in rows:
        anchor = r["head"] if r["side"] == "tail" else r["tail"]
        for key in (("all",), ("side", r["side"]), ("relation", r["relation"]), ("tier", tier[anchor])):
            by[(r["method"], *key, r["seed"])].append(r["rank"])
    groups = sorted({k[1:-1] for k in by})
    result: dict = {}
    for method in methods:
        result[method] = {}
        for g in groups:
            per_seed = [metrics(by[(method, *g, s)]) for s in sorted({k[-1] for k in by if k[0] == method})]
            per_seed = [m for m in per_seed if m["n"]]
            if per_seed:
                result[method]["/".join(g)] = summarise(per_seed)
    split_info = json.loads((SPLIT_DIR / "split.json").read_text())
    grid = {}
    for path in sorted(OUT.glob("grid*.json")):  # grid.json (embeddings) and grid_anyburl.json (rules)
        grid.update(json.loads(path.read_text()))
    tier_counts = Counter(tier[a] for a in anchors)
    payload = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "decision": "0047",
        "exploratory": True,
        "split": split_info,
        "anchor_tiers": dict(tier_counts),
        "chosen": {m: g["chosen"] for m, g in grid.items()},
        "results": result,
    }
    (OUT.parent / "link_prediction_v1.json").write_text(json.dumps(payload, indent=2) + "\n")
    (OUT.parent / "link_prediction_v1.md").write_text(render(payload))
    print(f"wrote {OUT.parent / 'link_prediction_v1.md'}")


def fmt(cell: dict | None, key: str = "mrr") -> str:
    if not cell:
        return "–"
    rng = cell.get(f"{key}_range")
    return f"{cell[key]:.3f}" + (f" ({rng[0]:.3f}–{rng[1]:.3f})" if rng else "")


def render(p: dict) -> str:
    s, res = p["split"], p["results"]
    methods = list(res)
    lines = [
        "# Link prediction on the core graph (Phase A, exploratory)",
        "",
        f"Generated {p['generated'][:10]} at commit `{p['commit'][:7]}` by `src/graph/link_prediction.py` "
        "(decision 0047); do not edit by hand. Post hoc and exploratory: no queries or relevance labels are used, "
        "and nothing here tests the frozen analysis plan.",
        "",
        f"Typed Wikidata relations between entities split by seed {s['seed']}: {s['typed_train']} training, "
        f"{s['valid']} validation, {s['test']} test, plus {s['context_train']} `about` and `in_period` edges kept in "
        f"training as context. The leakage rule removed {s['leak_removed']} training edges that joined the same two "
        f"nodes as a held-out triple; {s['returned_to_train']} held-out triples went back to training because a node "
        "would otherwise have had no training edge.",
        "",
        "Head and tail prediction against every node, filtered, realistic rank for ties. Embedding rows: the mean of "
        "5 seeds, with the lowest and highest seed in brackets; the heuristics are deterministic.",
        "",
        "## Overall (test)",
        "",
        "| Method | Setting | MRR | Hits@1 | Hits@3 | Hits@10 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for m in methods:
        c = res[m]["all"]
        ch = p["chosen"].get(m)
        setting = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in ch.items()) if ch else "no training"
        lines.append(f"| {m} | {setting} | {fmt(c)} | {fmt(c, 'hits@1')} | {fmt(c, 'hits@3')} | {fmt(c, 'hits@10')} |")
    lines += ["", "## MRR by coverage tier of the anchor entity", ""]
    lines += [
        "The anchor is the known side of the triple (the head when the tail is predicted). Tiers are the provisional "
        "ones of `src/queries/tiers.py` (decision 0031); entities outside the document-entity list are untiered.",
        "",
        "| Method | " + " | ".join(f"{t} (n={res[methods[0]].get('tier/' + t, {}).get('n', 0)})" for t in TIERS) + " |",
        "| --- |" + " --- |" * len(TIERS),
    ]
    for m in methods:
        lines.append(f"| {m} | " + " | ".join(fmt(res[m].get(f"tier/{t}")) for t in TIERS) + " |")
    relations = sorted(
        {k.split("/")[1] for k in res[methods[0]] if k.startswith("relation/")},
        key=lambda r: -res[methods[0]][f"relation/{r}"]["n"],
    )
    lines += ["", "## MRR by relation", "", "| Relation | n | " + " | ".join(methods) + " |"]
    lines.append("| --- | --- |" + " --- |" * len(methods))
    for r in relations:
        n = res[methods[0]][f"relation/{r}"]["n"]
        lines.append(f"| {r} | {n} | " + " | ".join(fmt(res[m].get(f"relation/{r}")) for m in methods) + " |")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- diagnose


def diagnose(model: str, config: dict, seeds: tuple[int, ...], losses: tuple[str, ...], epochs: int) -> None:
    """Training curves on validation edges only, to tell a training fault from genuine instability: loss, embedding
    norm and non-finite values every epoch, validation MRR every five. Test edges are never scored here."""
    from pykeen.models import model_resolver
    from pykeen.training import SLCWATrainingLoop
    from pykeen.training.callbacks import TrainingCallback

    nodes, train, valid, _, ranker = setup()
    tf, _ = factories(nodes, train, valid)
    out_path = OUT / f"diagnose_{model}.json"
    found = json.loads(out_path.read_text()) if out_path.exists() else {}

    class Watch(TrainingCallback):
        def __init__(self):
            super().__init__()
            self.rows = []

        def post_epoch(self, epoch: int, epoch_loss: float, **kwargs) -> None:
            weights = torch.cat([p.detach().flatten() for p in self.model.parameters()])
            row = {
                "epoch": epoch,
                "loss": float(epoch_loss),
                "norm": float(weights[torch.isfinite(weights)].norm()),
                "nonfinite": int((~torch.isfinite(weights)).sum()),
            }
            if epoch % 5 == 0:
                ranks = evaluate_model(self.model, tf, valid, ranker)
                row["valid_mrr"] = metrics(ranks["tail"] + ranks["head"])["mrr"]
                self.model.train()
            self.rows.append(row)
            print(model, row, flush=True)

    for loss in losses:
        for seed in seeds:
            torch.manual_seed(seed)
            np.random.seed(seed)
            m = model_resolver.make(
                model, embedding_dim=config["embedding_dim"], triples_factory=tf, loss=loss, random_seed=seed
            )
            loop = SLCWATrainingLoop(
                model=m,
                triples_factory=tf,
                optimizer="adam",
                optimizer_kwargs={"lr": config["lr"]},
                negative_sampler="basic",
                negative_sampler_kwargs={"num_negs_per_pos": NEGATIVES},
            )
            watch = Watch()
            loop.train(triples_factory=tf, num_epochs=epochs, batch_size=512, use_tqdm=False, callbacks=watch)
            found[f"{loss}_seed{seed}"] = {
                "model": model,
                **config,
                "loss": loss,
                "seed": seed,
                "curve": watch.rows,
                "commit": commit(),
            }
            out_path.write_text(json.dumps(found, indent=2) + "\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("split", "baselines", "train", "report", "diagnose"))
    p.add_argument("--grid", default="grid.json", help="results file; give parallel runs different names")
    p.add_argument("--protocol", choices=("v1", "v2"), default="v1")
    p.add_argument("--seeds", nargs="*", type=int, default=list(FINAL_SEEDS))
    p.add_argument("--losses", nargs="*", default=["nssa"])
    p.add_argument("--dim", type=int, default=64)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--models", nargs="*", default=list(MODELS))
    a = p.parse_args()
    if a.step == "split":
        write_split(split(read_edges()))
    elif a.step == "baselines":
        run_baselines()
    elif a.step == "train":
        run_training(tuple(a.models), a.protocol, a.grid)
    elif a.step == "diagnose":
        for model in a.models:
            diagnose(model, {"embedding_dim": a.dim, "lr": a.lr}, tuple(a.seeds), tuple(a.losses), a.epochs)
    else:
        report()


if __name__ == "__main__":
    main()
