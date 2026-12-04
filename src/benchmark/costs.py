"""What the study cost to run, and how fast the served systems answer.

Two parts, kept apart because they come from different places:

    recorded   read from the files each step wrote when it ran: the judge's dollar cost and tokens per pair
               (results/judging/*judgements*.jsonl, including the discarded pilot), each dense model's encoding time
               (results/retrieval/dense_*_v1.json) and each cross-encoder run's time
               (results/retrieval/runs/bge_reranker_*.json). Nothing is estimated.
    measured   (--latency) wall-clock time per query of what the live demo serves, through the server in-process:
               BM25 and BM25+RM3 search, and graph ranking (PPR, no hub weighting) from each query's region and
               period seeds. One warm-up pass, then every test query once; the hardware is written with the result.

Usage:
    uv run python -m src.benchmark.costs [--latency]
Output:
    results/benchmark/costs_v1.json and .md
"""

import argparse
import csv
import json
import platform
import statistics
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from src.corpus.wikimedia import ROOT

OUT = ROOT / "results/benchmark/costs_v1"
JUDGING = ROOT / "results/judging"
RETRIEVAL = ROOT / "results/retrieval"


def judge_costs(root: Path = ROOT) -> list[dict]:
    rows = []
    folder = root / "results/judging"
    for path in sorted([*folder.glob("*judgements*.jsonl"), *folder.glob("discarded/*.jsonl")]):
        pairs = cost = tokens_in = tokens_out = 0
        models = set()
        for line in path.open(encoding="utf-8"):
            r = json.loads(line)
            pairs += 1
            cost += r.get("cost_usd") or 0
            tokens_in += r.get("input_tokens") or 0
            tokens_out += r.get("output_tokens") or 0
            models.add(r.get("model"))
        rows.append({"file": str(path.relative_to(root)), "pairs": pairs, "usd": round(cost, 4),
                     "usd_per_1000_pairs": round(1000 * cost / pairs, 4) if pairs else None,
                     "input_tokens": tokens_in, "output_tokens": tokens_out, "models": sorted(m for m in models if m)})  # fmt: skip
    return rows


def encode_times(root: Path = ROOT) -> list[dict]:
    rows = []
    for path in sorted((root / "results/retrieval").glob("dense_*_v1.json")):
        d = json.loads(path.read_text())
        rows.append({"file": str(path.relative_to(root)), "model": d.get("repo"), "passages": d.get("passages"),
                     "seconds": d.get("encode_seconds"), "device": d.get("device"), "dtype": d.get("dtype")})  # fmt: skip
    return rows


def rerank_times(root: Path = ROOT) -> list[dict]:
    rows = []
    for path in sorted((root / "results/retrieval/runs").glob("bge_reranker_*.json")):
        d = json.loads(path.read_text())
        q, s = d.get("queries"), d.get("seconds")
        rows.append({"file": str(path.relative_to(root)), "model": d.get("model"), "queries": q,
                     "pairs": d.get("pairs_scored"), "seconds": s,
                     "seconds_per_query": round(s / q, 1) if q and s else None})  # fmt: skip
    return rows


def hardware() -> dict:
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
    memory = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip()
    return {"machine": platform.machine(), "system": platform.platform(), "chip": chip or platform.processor(),
            "memory_gb": round(int(memory) / 2**30) if memory.isdigit() else None,
            "python": platform.python_version()}  # fmt: skip


def summary_ms(seconds: list[float]) -> dict:
    ms = sorted(1000 * s for s in seconds)
    return {"queries": len(ms), "median_ms": round(statistics.median(ms), 1),
            "p95_ms": round(ms[max(0, round(0.95 * len(ms)) - 1)], 1), "max_ms": round(ms[-1], 1)}  # fmt: skip


def latency(split: str = "test") -> dict:
    from fastapi.testclient import TestClient

    from server.app import create_app

    queries = [
        r for r in csv.reader(open(ROOT / f"data/queries/{split}_v1.tsv", encoding="utf-8"), delimiter="\t") if r
    ]
    seeds = dict(r for r in csv.reader(open(ROOT / f"data/queries/{split}_v1_rp_seeds.tsv", encoding="utf-8"),
                                       delimiter="\t") if len(r) == 2)  # fmt: skip
    start = time.perf_counter()
    client = TestClient(create_app(use_keyword=True))
    load_seconds = time.perf_counter() - start

    def timed(path: str, params: dict) -> float:
        t = time.perf_counter()
        r = client.get(path, params=params)
        took = time.perf_counter() - t
        if r.status_code != 200:
            raise SystemExit(f"{path} {params}: HTTP {r.status_code} {r.text[:200]}")
        return took

    def graph_params(seed: str) -> dict:
        # The server takes at most ten seeds (it keeps the first ten); the run files used all of them, so this times
        # the served demo, not the experiment's PPR.
        return {"seeds": seed, "k": 10, "hub_power": 0}

    cases = {
        "bm25": [("/api/search", {"q": q, "lang": lang, "system": "bm25", "k": 10}) for q_id, lang, q in queries],
        "bm25_rm3": [("/api/search", {"q": q, "lang": lang, "system": "bm25_rm3", "k": 10}) for _, lang, q in queries],
        "graph_ppr": [("/api/graph/rank", graph_params(seeds[q_id])) for q_id, _, _ in queries if seeds.get(q_id)],
    }
    out = {}
    for name, calls in cases.items():
        for path, params in calls[:5]:
            timed(path, params)  # warm-up: JVM, caches
        out[name] = summary_ms([timed(path, params) for path, params in calls])
    return {"split": split, "server_load_seconds": round(load_seconds, 1), "hardware": hardware(), "systems": out,
            "note": "Through the FastAPI app in-process (no network); graph ranking uses the first ten seeds"}  # fmt: skip


def markdown(r: dict) -> str:
    lines = ["# Cost and speed", "",
             f"Generated {r['generated'][:10]} by `src/benchmark/costs.py`; do not edit by hand. Recorded figures are "
             "read from the files each step wrote; latency is measured on the hardware named below.", "",
             "## Relevance judging (OpenRouter)", "",
             "| File | Pairs | US$ | US$ per 1,000 pairs | Input tokens | Output tokens | Model |",
             "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for j in r["judging"]:
        lines.append(f"| `{j['file']}` | {j['pairs']:,} | {j['usd']:.2f} | {j['usd_per_1000_pairs']:.3f} | "
                     f"{j['input_tokens']:,} | {j['output_tokens']:,} | {', '.join(j['models'])} |")  # fmt: skip
    t = r["judging_total"]
    lines += [f"| **All** | **{t['pairs']:,}** | **{t['usd']:.2f}** | | | | |", "",
              "## Dense encoding of the corpus passages", "",
              "| Report | Model | Passages | Hours | Device | Precision |", "| --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for e in r["encoding"]:
        lines.append(
            f"| {Path(e['file']).stem} | {e['model']} | {e['passages']:,} | {e['seconds'] / 3600:.2f} | {e['device']} | {e['dtype']} |"
        )
    lines += ["", "## Cross-encoder reranking", "",
              "| Run | Queries | Pairs scored | Hours | Seconds per query |", "| --- | --- | --- | --- | --- |"]  # fmt: skip
    for x in r["reranking"]:
        name = Path(x["file"]).stem
        lines.append(
            f"| {name} | {x['queries']} | {x['pairs']:,} | {x['seconds'] / 3600:.2f} | {x['seconds_per_query']} |"
        )
    if r.get("latency"):
        lat = r["latency"]
        hw = lat["hardware"]
        lines += ["", f"## Query latency of the served systems ({lat['split']} queries)", "",
                  f"{hw['chip']}, {hw['memory_gb']} GB, {hw['system']}, Python {hw['python']}. {lat['note']}. "
                  f"Server start-up (corpus, graph, indexes): {lat['server_load_seconds']} s.", "",
                  "| System | Queries | Median ms | 95th percentile ms | Max ms |", "| --- | --- | --- | --- | --- |"]  # fmt: skip
        for name, s in lat["systems"].items():
            lines.append(f"| {name} | {s['queries']} | {s['median_ms']} | {s['p95_ms']} | {s['max_ms']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--latency", action="store_true", help="also measure query latency through the server")
    a = p.parse_args()
    judging = judge_costs()
    result = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        "judging": judging,
        "judging_total": {"pairs": sum(j["pairs"] for j in judging), "usd": round(sum(j["usd"] for j in judging), 2)},
        "encoding": encode_times(),
        "reranking": rerank_times(),
    }
    if a.latency:
        result["latency"] = latency()
    elif OUT.with_suffix(".json").exists():
        # Keep the last measurement when only the recorded part is rebuilt.
        result["latency"] = json.loads(OUT.with_suffix(".json").read_text()).get("latency")
    OUT.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    OUT.with_suffix(".md").write_text(markdown(result))
    print(f"wrote {OUT.with_suffix('.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
