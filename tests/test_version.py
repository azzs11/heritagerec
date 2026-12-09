"""Tests for the version the server reports (server/version.py): the header on every response, and the full form
in /health and /search beside their /api/ names."""

import gzip
import hashlib
import json
import os

import pytest
from fastapi.testclient import TestClient

from server import version
from server.app import create_app
from server.components import Paths

HAVE_KEYWORD = all((Paths().indexes / lang).exists() for lang in ("en", "hi", "kn")) and Paths().records.exists()
HAVE_JAVA = bool(os.environ.get("JAVA_HOME")) or (Paths().root / ".env").exists()


def empty_paths(tmp_path) -> Paths:
    return Paths(
        root=tmp_path,
        records=tmp_path / "corpus_v1/records.jsonl.gz",
        manifest=tmp_path / "corpus_v1/manifest.json",
        nodes=tmp_path / "n.gz",
        edges=tmp_path / "e.gz",
        explorer_nodes=tmp_path / "x.gz",
        communities=tmp_path / "c.gz",
        indexes=tmp_path / "bm25_v1",
        results=tmp_path / "results",
    )


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(use_keyword=False))


def check_fields(v: dict) -> None:
    assert set(v) == {"commit", "model", "index", "corpus"}
    assert v["commit"]
    assert v["model"]["systems"] == ["bm25", "bm25_rm3"]
    assert v["model"]["bm25"] == {"k1": 0.9, "b": 0.4}
    assert set(v["index"]) == {"name", "on_disk", "passages_sha256", "built", "commit"}
    assert set(v["corpus"]) == {"name", "sha256", "manifest_sha256", "matches_manifest", "records"}


def test_health_reports_the_version_under_both_names(client):
    a, b = client.get("/api/health"), client.get("/health")
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()
    check_fields(a.json()["version"])
    # The index and corpus the release describes, read from the tracked files.
    v = a.json()["version"]
    assert v["index"]["name"] == "bm25_v1" and len(v["index"]["passages_sha256"]) == 64
    assert v["corpus"]["name"] == "corpus_v1" and v["corpus"]["records"] == 14485


@pytest.mark.parametrize(
    "url, status",
    [
        ("/api/health", 200),
        ("/health", 200),
        ("/api/graph/overview", 200),
        ("/api/graph/node/not-a-node", 404),
        ("/api/graph/rank?seeds=Q1&restart=7", 422),  # FastAPI's own validation error
        ("/api/search?q=fort", 503),  # keyword search is off in this client
        ("/search?q=fort", 503),
        ("/no/such/route", 404),
        ("/docs", 200),
    ],
)
def test_every_response_carries_the_version_header(client, url, status):
    r = client.get(url)
    assert r.status_code == status, url
    assert r.headers[version.HEADER] == version.header(client.app.state.version)


def test_header_names_commit_corpus_index_and_pyserini(client):
    h = client.get("/health").headers[version.HEADER]
    parts = dict(p.split("=", 1) for p in h.split("; "))
    assert list(parts) == ["commit", "corpus", "index", "pyserini"]
    assert parts["commit"] == client.app.state.version["commit"][:12]


def test_commit_comes_from_git_sha_when_set(monkeypatch, tmp_path):
    monkeypatch.setenv("GIT_SHA", "abc123def456")
    assert version.commit(Paths()) == "abc123def456"
    # Outside a checkout and without GIT_SHA, it says so rather than guessing.
    monkeypatch.delenv("GIT_SHA")
    assert version.commit(empty_paths(tmp_path)) == "unknown"


def test_a_server_with_nothing_on_disk_still_reports_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.delenv("GIT_SHA", raising=False)
    c = TestClient(create_app(empty_paths(tmp_path), use_keyword=True))
    r = c.get("/health")
    assert r.status_code == 200
    v = r.json()["version"]
    check_fields(v)
    assert v["commit"] == "unknown"
    assert v["index"]["on_disk"] is False and v["index"]["passages_sha256"] is None
    assert v["corpus"]["sha256"] is None and v["corpus"]["matches_manifest"] is None
    assert r.headers[version.HEADER] == "commit=unknown; corpus=missing; index=missing; pyserini=" + (
        v["model"]["pyserini"] or "missing"
    )
    assert c.get("/search?q=fort").headers[version.HEADER] == r.headers[version.HEADER]


def test_the_corpus_hash_is_of_the_loaded_file_not_copied_from_the_manifest(tmp_path):
    p = empty_paths(tmp_path)
    p.records.parent.mkdir(parents=True)
    p.records.write_bytes(gzip.compress(b'{"id": "x"}\n', mtime=0))
    sha = hashlib.sha256(p.records.read_bytes()).hexdigest()
    p.manifest.write_text(json.dumps({"snapshot": {"sha256": sha, "records": 1}}))
    assert version.corpus(p) == {
        "name": "corpus_v1",
        "sha256": sha,
        "manifest_sha256": sha,
        "matches_manifest": True,
        "records": 1,
    }
    p.manifest.write_text(json.dumps({"snapshot": {"sha256": "0" * 64, "records": 1}}))
    assert version.corpus(p)["matches_manifest"] is False


def test_the_static_site_carries_the_header_too(tmp_path):
    site = tmp_path / "out"
    site.mkdir()
    (site / "index.html").write_text("<!doctype html><title>t</title>")
    c = TestClient(create_app(use_keyword=False, site=site))
    r = c.get("/")
    assert r.status_code == 200 and "<title>t</title>" in r.text
    assert version.HEADER in r.headers
    # The API answers before the site, under both names.
    assert c.get("/health").json()["version"] == c.get("/api/health").json()["version"]


@pytest.mark.skipif(not (HAVE_KEYWORD and HAVE_JAVA), reason="needs Java, the BM25 indexes and the corpus snapshot")
def test_search_returns_the_version_under_both_names():
    c = TestClient(create_app())
    a = c.get("/api/search", params={"q": "Hoysala temples Belur", "k": 3})
    b = c.get("/search", params={"q": "Hoysala temples Belur", "k": 3})
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json()
    v = a.json()["version"]
    check_fields(v)
    assert v == c.get("/health").json()["version"]
    assert v["index"]["on_disk"] is True and v["corpus"]["sha256"]
    assert a.json()["results"], "a real query should find documents"
    assert a.headers[version.HEADER] == version.header(v)
