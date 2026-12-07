"""Knowledge-graph embeddings for retrieval, Phase B of decision 0047: a learned structural baseline beside
PageRank (B1), and completion as a separate edge layer (B2).

Post hoc and exploratory (decision 0047; analysis plan Section 8). The model and its setting are the ones Phase A
chose by validation MRR (`results/graph/link_prediction_v1/grid.json`); here it is trained once on the whole
repaired core graph for the median best epoch of Phase A's five seeds.

    train      the chosen model on every edge of the repaired core graph; saved outside the repository
    run        B1: a document's score for a query is the model's probability that the document is "about" the seed
               (or "in period" for a century seed), a softmax over all documents, mixed by the seed weights as
               PageRank mixes them; the top 100 form a TREC run
    predict    B2: for every typed relation, every entity that has heads of that relation in the graph gets its most
               likely new tail among the relation's known tails (type-constrained, Krompass et al. 2015); the
               predictions not already in the graph are ranked by that probability. `--top N` keeps the first N
               as the layer `predicted_n<N>` (data/graph/predicted_n<N>_v1/), never in core
    choose     the layer size for test, from dev only: the predicted_n<N> PageRank run with the highest dev nDCG@10,
               ties to the smaller N; N = 0 (no layer) when none beats PageRank without it. Written to
               results/graph/predicted_rule_v1.json before any test run
    sheet      Phase C: the top 50 predictions whose head is a sparse-tier entity, for the author to keep or drop

Usage:
    uv run python -m src.graph_retrieval.kge train
    uv run python -m src.graph_retrieval.kge run --queries data/queries/dev_v1_rp_seeds.tsv --name kge_rp_dev_v1
    uv run python -m src.graph_retrieval.kge predict --top 500 1000 2000
    uv run python -m src.graph_retrieval.kge choose
    uv run python -m src.graph_retrieval.kge sheet
Outputs:
    $KGE_DIR (default ~/heritagerec_embeddings/kge_v1): model.pt and maps.json
    results/retrieval/runs/<name>.trec; data/graph/predicted_n<N>_v1/edges.tsv.gz; results/graph/predicted_v1.json
    data/graph/predicted_sheet_v1.csv
"""

import argparse
import csv
import gzip
import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from src.corpus.wikimedia import ROOT
from src.graph.link_prediction import CONTEXT_RELATIONS, LOSS, NEGATIVES, OUT, Triple, commit, read_edges
from src.graph_retrieval.ppr import DOC_DEPTH, NODES, RUNS, parse_seeds

KGE_DIR = Path(os.environ.get("KGE_DIR", Path.home() / "heritagerec_embeddings/kge_v1"))
LAYER_DIR = ROOT / "data/graph"
SHEET = ROOT / "data/graph/predicted_sheet_v1.csv"
SHEET_SIZE = 50
SEED = 0


def chosen(protocol: str = os.environ.get("KGE_PROTOCOL", "v1")) -> tuple[str, dict, int]:
    """The embedding model and setting with the best validation MRR in Phase A's grids for this protocol (test is
    never used to choose), and its median best epoch over the five seeds. v2 entries are named <model>_v2."""
    grid: dict = {}
    for path in sorted(OUT.glob("grid*.json")):
        grid.update(json.loads(path.read_text()))
    grid = {k: v for k, v in grid.items() if v.get("protocol", "v1") == protocol and k != "anyburl"}
    best = max(grid, key=lambda m: max(t["valid"]["mrr"] for t in grid[m]["grid"]))
    epochs = int(statistics.median(f["epochs"] for f in grid[best]["finals"]))
    return best.removesuffix(f"_{protocol}"), grid[best]["chosen"], epochs


def document_ids() -> set[str]:
    return {
        json.loads(line)["id"]
        for line in gzip.open(NODES, "rt", encoding="utf-8")
        if json.loads(line)["kind"] == "document"
    }


def factory(edges: list[Triple]):
    from pykeen.triples import TriplesFactory

    nodes = sorted({n for h, _, t in edges for n in (h, t)})
    relations = sorted({r for _, r, _ in edges})
    return TriplesFactory.from_labeled_triples(
        np.array(edges, dtype=str),
        create_inverse_triples=True,
        entity_to_id={n: i for i, n in enumerate(nodes)},
        relation_to_id={r: i for i, r in enumerate(relations)},
    )


def train() -> None:
    from functools import partial

    import torch
    from pykeen.models import model_resolver
    from pykeen.training import LCWATrainingLoop, SLCWATrainingLoop
    from pykeen.utils import set_random_seed

    from src.graph.link_prediction import BILINEAR, V2_BATCH, V2_INIT_STD

    protocol = os.environ.get("KGE_PROTOCOL", "v1")
    name, config, epochs = chosen(protocol)
    edges = read_edges()
    tf = factory(edges)
    set_random_seed(SEED)
    if protocol == "v2" and name in BILINEAR:  # the v2 recipe of Phase A (0047 addendum)
        init = partial(torch.nn.init.normal_, std=V2_INIT_STD)
        n3 = config.get("n3") or 0.0
        model = model_resolver.make(
            name,
            triples_factory=tf,
            embedding_dim=config["embedding_dim"],
            loss="crossentropy",
            entity_initializer=init,
            relation_initializer=init,
            regularizer="lp" if n3 else None,
            regularizer_kwargs={"p": 3.0, "weight": n3} if n3 else None,
            random_seed=SEED,
        )
        loop = LCWATrainingLoop(
            model=model, triples_factory=tf, optimizer=torch.optim.Adam(model.parameters(), lr=config["lr"])
        )
        batch = V2_BATCH
    else:
        model = model_resolver.make(
            name, triples_factory=tf, embedding_dim=config["embedding_dim"], loss=LOSS[name], random_seed=SEED
        )
        loop = SLCWATrainingLoop(
            model=model,
            triples_factory=tf,
            optimizer=torch.optim.Adam(model.parameters(), lr=config["lr"]),
            negative_sampler="basic",
            negative_sampler_kwargs={"num_negs_per_pos": NEGATIVES},
        )
        batch = 512
    loop.train(triples_factory=tf, num_epochs=epochs, batch_size=batch, use_tqdm=False)
    KGE_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(model, KGE_DIR / "model.pt")
    meta = {
        "model": name,
        "protocol": protocol,
        **config,
        "epochs": epochs,
        "seed": SEED,
        "triples": len(edges),
        "commit": commit(),
        "trained": datetime.now(UTC).isoformat(timespec="seconds"),
        "entity_to_id": tf.entity_to_id,
        "relation_to_id": tf.relation_to_id,
    }
    (KGE_DIR / "maps.json").write_text(json.dumps(meta))
    print(f"trained {name} {config} for {epochs} epochs on {len(edges)} edges -> {KGE_DIR}")


class Embedded:
    def __init__(self, folder: Path | None = None):
        import torch

        folder = folder or KGE_DIR

        self.model = torch.load(folder / "model.pt", weights_only=False, map_location="cpu")
        self.model.eval()
        meta = json.loads((folder / "maps.json").read_text())
        self.meta = {k: v for k, v in meta.items() if not k.endswith("_to_id")}
        self.e, self.r = meta["entity_to_id"], meta["relation_to_id"]
        self.ids = sorted(self.e, key=self.e.get)

    def heads(self, relation: str, tail: str) -> np.ndarray:
        """Scores of every node as the head of (?, relation, tail)."""
        import torch

        with torch.no_grad():
            batch = torch.tensor([[self.r[relation], self.e[tail]]], dtype=torch.long)
            return self.model.predict_h(batch).cpu().numpy()[0]

    def tails(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        """Scores of every node as the tail of each (head, relation)."""
        import torch

        with torch.no_grad():
            batch = torch.tensor([[self.e[h], self.r[r]] for h, r in pairs], dtype=torch.long)
            return self.model.predict_t(batch).cpu().numpy()


def softmax(x: np.ndarray) -> np.ndarray:
    z = np.exp(x - x.max())
    return z / z.sum()


def document_scores(emb: Embedded, doc_index: np.ndarray, seeds: dict[str, float]) -> np.ndarray:
    """A mixture over the seeds of P(document | seed): softmax over documents of the model's score for
    (document, about, seed), or (document, in_period, seed) for a century."""
    known = {s: w for s, w in seeds.items() if s in emb.e and w > 0}
    out = np.zeros(len(doc_index))
    total = sum(known.values())
    for s, w in known.items():
        relation = "in_period" if s.startswith("century:") else "about"
        out += (w / total) * softmax(emb.heads(relation, s)[doc_index])
    return out


def run(queries: Path, name: str) -> None:
    emb = Embedded()
    docs = sorted(document_ids() & set(emb.e))
    doc_index = np.array([emb.e[d] for d in docs])
    RUNS.mkdir(parents=True, exist_ok=True)
    out = RUNS / f"{name}.trec"
    with open(out, "w", encoding="utf-8") as f:
        for line in open(queries, encoding="utf-8"):
            qid, _, seeds = line.rstrip("\n").partition("\t")
            parsed = parse_seeds(seeds)
            if not any(s in emb.e for s in parsed):
                continue  # no seed in the graph: nothing to rank, as PageRank returns nothing
            x = document_scores(emb, doc_index, parsed)
            top = sorted(range(len(docs)), key=lambda i: (-x[i], docs[i]))[:DOC_DEPTH]
            for rank, i in enumerate(top, 1):
                f.write(f"{qid} Q0 {docs[i]} {rank} {x[i]:.10f} {name}\n")
    print(f"wrote {out}")


def predictions(emb: Embedded, edges: list[Triple]) -> list[dict]:
    """Each (entity, relation) pair's most likely new tail among the relation's known tails, for entities that
    already head that relation somewhere in the graph's domain: the relation's known heads' kind of node."""
    existing = set(edges)
    linked = {(h, t) for h, _, t in edges} | {(t, h) for h, _, t in edges}
    heads_of, tails_of = defaultdict(set), defaultdict(set)
    for h, r, t in edges:
        if r not in CONTEXT_RELATIONS:
            heads_of[r].add(h)
            tails_of[r].add(t)
    out = []
    for r in sorted(heads_of):
        tails = sorted(tails_of[r])
        tail_index = np.array([emb.e[t] for t in tails])
        heads = sorted(heads_of[r])
        for i in range(0, len(heads), 256):
            chunk = heads[i : i + 256]
            scores = emb.tails([(h, r) for h in chunk])[:, tail_index]
            for h, row in zip(chunk, scores):
                p = softmax(row)
                for j in np.argsort(-p, kind="stable"):
                    t = tails[j]
                    if t == h or (h, r, t) in existing or (h, t) in linked:
                        continue
                    out.append({"head": h, "relation": r, "tail": t, "probability": float(p[j])})
                    break
    return sorted(out, key=lambda x: (-x["probability"], x["head"], x["relation"]))


def select(preds: list[dict], n: int, edges: list[Triple]) -> list[dict]:
    """The first n predictions, shared across relations in proportion to each relation's edges in the graph (largest
    remainders), best first within a relation. A softmax over few possible tails gives higher probabilities, so one
    ranking across relations would fill the layer with small relations such as architect."""
    sizes = Counter(r for _, r, _ in edges if r not in CONTEXT_RELATIONS)
    by = defaultdict(list)
    for p in preds:  # already best first
        by[p["relation"]].append(p)
    total = sum(sizes[r] for r in by)
    exact = {r: n * sizes[r] / total for r in by}
    quota = {r: int(exact[r]) for r in by}
    for r in sorted(by, key=lambda r: (-(exact[r] - quota[r]), r))[: n - sum(quota.values())]:
        quota[r] += 1
    out = [p for r in by for p in by[r][: quota[r]]]
    return sorted(out, key=lambda x: (-x["probability"], x["head"], x["relation"]))


def predict(tops: list[int]) -> None:
    emb = Embedded()
    edges = read_edges()
    preds = predictions(emb, edges)
    for n in tops:
        folder = LAYER_DIR / f"predicted_n{n}_v1"
        folder.mkdir(parents=True, exist_ok=True)
        with gzip.open(folder / "edges.tsv.gz", "wt", encoding="utf-8") as f:
            f.write("source\trelation\ttarget\tlayer\torigin\tprobability\n")
            for p in select(preds, n, edges):
                f.write(
                    f"{p['head']}\t{p['relation']}\t{p['tail']}\tpredicted\t{emb.meta['model']}\t{p['probability']:.6f}\n"
                )
    with gzip.open(LAYER_DIR / "predicted_all_v1.tsv.gz", "wt", encoding="utf-8") as f:
        f.write("head\trelation\ttail\tprobability\n")
        for p in preds:
            f.write(f"{p['head']}\t{p['relation']}\t{p['tail']}\t{p['probability']:.6f}\n")
    report = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "decision": "0047",
        "exploratory": True,
        "model": emb.meta,
        "candidates": len(preds),
        "layers": {f"predicted_n{n}": len(select(preds, n, edges)) for n in tops},
        "by_relation": {n: dict(Counter(p["relation"] for p in select(preds, n, edges)).most_common()) for n in tops},
    }
    (ROOT / "results/graph/predicted_v1.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("candidates", "layers")}))


RULE = ROOT / "results/graph/predicted_rule_v1.json"


def choose(summary: Path = ROOT / "results/benchmark/dev_kge_v1/summary.json") -> dict:
    systems = json.loads(summary.read_text())["systems"]
    base = systems["ppr_rp_hub0_dev_v1"]["measures"]["nDCG@10"]["mean"]
    sizes = sorted(int(k.split("_p")[-1].split("_")[0]) for k in systems if k.startswith("ppr_rp_hub0_p"))
    scores = {n: systems[f"ppr_rp_hub0_p{n}_dev_v1"]["measures"]["nDCG@10"]["mean"] for n in sizes}
    best = min(sizes, key=lambda n: (-scores[n], n)) if sizes else 0
    chosen = best if sizes and scores[best] > base else 0
    rule = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit(),
        "decision": "0047",
        "rule": "highest dev nDCG@10 of PageRank with the layer; ties to smaller N; 0 if none beats no layer",
        "dev_ndcg10_without_layer": base,
        "dev_ndcg10_by_size": scores,
        "chosen_n": chosen,
    }
    RULE.write_text(json.dumps(rule, indent=2) + "\n")
    print(json.dumps(rule))
    return rule


def labels() -> dict[str, str]:
    out = {}
    for line in gzip.open(NODES, "rt", encoding="utf-8"):
        n = json.loads(line)
        lab = n.get("labels", {})
        out[n["id"]] = lab.get("en") or next(iter(lab.values()), "")
    return out


def sheet() -> None:
    """Phase C: the top predictions whose head is a sparse-tier entity, with labels and Wikidata links."""
    from src.graph.link_prediction import entity_tiers

    with gzip.open(LAYER_DIR / "predicted_all_v1.tsv.gz", "rt", encoding="utf-8") as f:
        preds = list(csv.DictReader(f, delimiter="\t"))
    tiers = entity_tiers({p["head"] for p in preds})
    name = labels()
    rows = [p for p in preds if tiers.get(p["head"]) == "sparse"][:SHEET_SIZE]
    if SHEET.exists():
        raise SystemExit(f"{SHEET} exists; it may hold the author's decisions")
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
                "probability",
                "head_url",
                "decision",
                "source",
                "note",
            ]
        )
        for i, p in enumerate(rows, 1):
            w.writerow(
                [
                    f"p{i:03d}",
                    p["head"],
                    name.get(p["head"], ""),
                    p["relation"],
                    p["tail"],
                    name.get(p["tail"], ""),
                    p["probability"],
                    f"https://www.wikidata.org/wiki/{p['head']}",
                    "",
                    "",
                    "",
                ]
            )
    print(f"wrote {SHEET} ({len(rows)} rows)")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("train", "run", "predict", "choose", "sheet"))
    p.add_argument("--queries", type=Path)
    p.add_argument("--name")
    p.add_argument("--top", nargs="*", type=int, default=[500, 1000, 2000])
    a = p.parse_args()
    if a.step == "train":
        train()
    elif a.step == "run":
        if not (a.queries and a.name):
            raise SystemExit("give --queries and --name")
        run(a.queries, a.name)
    elif a.step == "predict":
        predict(a.top)
    elif a.step == "choose":
        choose()
    else:
        sheet()


if __name__ == "__main__":
    main()
