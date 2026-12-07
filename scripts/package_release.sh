#!/usr/bin/env bash
# Assemble the files of a release into dist/heritagerec-<version>/ with a SHA-256 list, and a .tar.gz of it. Nothing
# is tagged, pushed or uploaded: the author attaches the archive to a GitHub release, which Zenodo then archives
# with a DOI (REPRODUCE.md, docs/release/).
#
# Usage: bash scripts/package_release.sh v2.0.0
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION=${1:?give a version, e.g. v2.0.0}
OUT=dist/heritagerec-$VERSION
rm -rf "$OUT" && mkdir -p "$OUT"

# The benchmark: queries, labels, runs, the judge's saved labels, and how to load them.
mkdir -p "$OUT/benchmark"
cp data/queries/{dev,test}_v1.{tsv,jsonl} data/queries/translate_{dev,test}_v1.tsv "$OUT/benchmark/"
cp data/qrels/{dev,test}_v1.qrels "$OUT/benchmark/"
cp results/judging/{dev,test}_judgements_v1.jsonl "$OUT/benchmark/"
mkdir -p "$OUT/benchmark/runs" && cp results/retrieval/runs/*_{dev,test}_v1.trec "$OUT/benchmark/runs/"
cp src/benchmark/loader.py "$OUT/benchmark/"
# The corpus manifest and data card (the snapshot itself is large and goes to Zenodo as its own file).
mkdir -p "$OUT/corpus" && cp docs/data_card.md "$OUT/corpus/"
[ -f data/corpus_v1/manifest.json ] && cp data/corpus_v1/manifest.json "$OUT/corpus/"
# The graph, its provenance and the results.
mkdir -p "$OUT/graph" && cp data/graph/core_v1/*.gz "$OUT/graph/"
cp -r results "$OUT/results"
cp README.md REPRODUCE.md LICENSE CITATION.cff "$OUT/"

(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
tar -C dist -czf "dist/heritagerec-$VERSION.tar.gz" "heritagerec-$VERSION"
echo "wrote dist/heritagerec-$VERSION.tar.gz ($(wc -l < "$OUT/SHA256SUMS") files listed in SHA256SUMS)"
