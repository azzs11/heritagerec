"""What is running: the code commit, the ranking model, the index and the corpus, read once at startup.

Every response carries it in the `X-HeritageRec-Version` header; `/health` and `/search` also return it in full.
Nothing is assumed: a part that is not on disk is reported as missing, and the corpus hash is computed from the file
that is actually loaded, next to the hash the manifest records, so a copy that differs from the release shows it.
"""

import hashlib
import json
import os
import subprocess
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version

from server.components import Paths

HEADER = "X-HeritageRec-Version"
INDEX_REPORT = "retrieval/bm25_index_v1.json"


def commit(paths: Paths) -> str:
    """GIT_SHA when the image build sets it, else the checkout's HEAD, else "unknown"."""
    if sha := os.environ.get("GIT_SHA", "").strip():
        return sha
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=paths.root, capture_output=True, text=True, timeout=5, check=True
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _read_json(path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _sha256(path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def model() -> dict:
    from src.retrieval.bm25 import BM25, RM3

    try:
        pyserini = package_version("pyserini")
    except PackageNotFoundError:
        pyserini = None
    return {"systems": ["bm25", "bm25_rm3"], "bm25": BM25, "rm3": RM3, "pyserini": pyserini}


def index(paths: Paths) -> dict:
    report = _read_json(paths.results / INDEX_REPORT) or {}
    return {
        "name": paths.indexes.name,
        "on_disk": all((paths.indexes / lang).exists() for lang in ("en", "hi", "kn")),
        "passages_sha256": report.get("passages_sha256"),
        "built": report.get("built"),
        "commit": report.get("commit"),
    }


def corpus(paths: Paths) -> dict:
    manifest = _read_json(paths.manifest) or {}
    snapshot = manifest.get("snapshot", {})
    sha = _sha256(paths.records)
    return {
        "name": paths.records.parent.name,
        "sha256": sha,
        "manifest_sha256": snapshot.get("sha256"),
        "matches_manifest": None if sha is None else sha == snapshot.get("sha256"),
        "records": snapshot.get("records"),
    }


def build(paths: Paths) -> dict:
    return {"commit": commit(paths), "model": model(), "index": index(paths), "corpus": corpus(paths)}


def header(v: dict) -> str:
    """A short form for the header: commit, corpus and index hashes (12 characters) and the pyserini version."""

    def short(x: str | None) -> str:
        return x[:12] if x else "missing"

    return (
        f"commit={short(v['commit'])}; corpus={short(v['corpus']['sha256'])}; "
        f"index={short(v['index']['passages_sha256']) if v['index']['on_disk'] else 'missing'}; "
        f"pyserini={v['model']['pyserini'] or 'missing'}"
    )
