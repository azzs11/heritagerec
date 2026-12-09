"""Measure the runtime image: its size as `docker image ls` reports it, and its cold start.

Cold start is timed from `docker run` until the server first answers 200 on /api/health, then until the first
search answers (any status: without the private data it is 503, which is reported as such). Each start is a new
container; the median of the runs is reported, with every run kept. Nothing is typed in by hand: the README quotes
the file this writes.

Usage:
    python scripts/image_report.py heritagerec:runtime [--runs 5] [--data DIR] [--out results/deploy/image_v1]

    --data   a folder holding data/corpus_v1/records.jsonl.gz and data/indexes/bm25_v1, mounted read-only, so the
             first search runs for real; without it the server starts without the corpus and the indexes.

Output: <out>.json and <out>.md
"""

import argparse
import json
import platform
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 18080
TIMEOUT_S = 300
QUERY = "/api/search?q=Hoysala%20temples%20Belur&k=10"


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=True).stdout.strip()


def image_env(image: str) -> dict:
    pairs = json.loads(docker("image", "inspect", "--format", "{{json .Config.Env}}", image))
    return dict(p.split("=", 1) for p in pairs)


def status(url: str) -> int | None:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        return None


def one_start(image: str, mounts: list[str]) -> dict:
    t0 = time.perf_counter()
    cid = docker("run", "-d", "-p", f"{PORT}:8080", *mounts, image)
    try:
        health = None
        while time.perf_counter() - t0 < TIMEOUT_S:
            if status(f"http://127.0.0.1:{PORT}/api/health") == 200:
                health = time.perf_counter() - t0
                break
            time.sleep(0.1)
        if health is None:
            raise SystemExit(f"no 200 from /api/health within {TIMEOUT_S} s:\n{docker('logs', cid)}")
        code = status(f"http://127.0.0.1:{PORT}{QUERY}")
        search = time.perf_counter() - t0
        return {"to_health_s": round(health, 3), "to_first_search_s": round(search, 3), "first_search_status": code}
    finally:
        subprocess.run(["docker", "rm", "-f", cid], capture_output=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--data", type=Path, help="folder with data/corpus_v1/records.jsonl.gz and data/indexes")
    parser.add_argument("--out", type=Path, default=ROOT / "results/deploy/image_v1")
    args = parser.parse_args()

    mounts: list[str] = []
    if args.data:
        d = args.data.resolve()
        mounts = [
            "-v", f"{d}/data/corpus_v1/records.jsonl.gz:/app/data/corpus_v1/records.jsonl.gz:ro",
            "-v", f"{d}/data/indexes:/app/data/indexes:ro",
        ]  # fmt: skip

    # Two different measures, both kept as Docker reports them. With the containerd image store (Docker 29 on the
    # CI runners) `docker image ls` shows the unpacked size on disk, while `docker image inspect` .Size is the size
    # of the image's content (its layers as stored and pushed).
    inspect_bytes = int(docker("image", "inspect", "--format", "{{.Size}}", args.image))
    repo, _, tag = args.image.partition(":")
    ls_row = json.loads(docker("image", "ls", "--format", "{{json .}}", f"{repo}:{tag or 'latest'}").splitlines()[0])
    listed = ls_row["Size"]
    runs = [one_start(args.image, mounts) for _ in range(args.runs)]

    report = {
        "built": datetime.now(UTC).isoformat(timespec="seconds"),
        "image": args.image,
        "image_id": docker("image", "inspect", "--format", "{{.Id}}", args.image),
        "commit": image_env(args.image).get("GIT_SHA", "unknown"),
        "size": {
            "docker_image_ls": listed,
            "docker_image_ls_row": ls_row,
            "docker_image_inspect_bytes": inspect_bytes,
            "storage_driver": docker("info", "--format", "{{.Driver}}"),
        },
        "host": {"machine": platform.machine(), "system": platform.system(), "docker": docker("version", "-f", "{{.Server.Version}}")},
        "data_mounted": bool(args.data),
        "cold_start": {
            "runs": runs,
            "median_to_health_s": round(statistics.median(r["to_health_s"] for r in runs), 3),
            "median_to_first_search_s": round(statistics.median(r["to_first_search_s"] for r in runs), 3),
            "first_search_status": sorted({r["first_search_status"] for r in runs}, key=str),
        },
    }  # fmt: skip
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    c = report["cold_start"]
    data = "corpus and BM25 indexes mounted" if args.data else "no private data mounted"
    md = [
        f"Generated {report['built'][:10]} by `scripts/image_report.py` for `{args.image}` "
        f"(commit `{report['commit'][:12]}`, {report['host']['machine']}, Docker {report['host']['docker']}); "
        "do not edit by hand.",
        "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Image size, `docker image ls` (on disk, unpacked) | {listed} |",
        f"| Content size, `docker image inspect` (layers as stored and pushed) | {inspect_bytes / 1e9:.2f} GB "
        f"({inspect_bytes:,} bytes) |",
        f"| Cold start to first 200 on /api/health (median of {len(runs)}) | {c['median_to_health_s']:.2f} s |",
        f"| Cold start to first search answer (median of {len(runs)}) | {c['median_to_first_search_s']:.2f} s |",
        f"| First search status | {', '.join(map(str, c['first_search_status']))} ({data}) |",
        "",
        f"Storage driver: {report['size']['storage_driver']}. The first start of {len(runs)} includes reading the "
        "image from disk; the median is reported and every run is in the JSON file.",
        "",
    ]
    args.out.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
