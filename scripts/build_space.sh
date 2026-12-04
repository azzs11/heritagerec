#!/usr/bin/env bash
# Assembles the live demo (decision 0012 addendum) into a folder outside the repository, ready for `docker build`
# and for upload to a Hugging Face Space. Only files the server reads go in: the tracked code, the built site, the
# graph and explorer files, the gazetteer, the corpus records and BM25 indexes (built locally, not in git), and the
# tracked JSON result files the Ledger lists. Nothing is generated here except the site build and the pinned
# dependency list.
#
# Usage: bash scripts/build_space.sh <out-folder>
set -euo pipefail
cd "$(dirname "$0")/.."

OUT=${1:?usage: bash scripts/build_space.sh <out-folder>}
case "$(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT")" in
  "$PWD"/*) echo "the output folder must be outside the repository"; exit 1 ;;
esac
for need in data/corpus_v1/records.jsonl.gz data/indexes/bm25_v1; do
  [ -e "$need" ] || { echo "$need is missing: build the corpus and indexes first (README, Run it yourself)"; exit 1; }
done

rm -rf "$OUT" && mkdir -p "$OUT"
copy_tracked() { git ls-files -z -- "$@" | rsync -a --from0 --files-from=- ./ "$OUT/"; }

echo "== code"
copy_tracked server src pyproject.toml uv.lock LICENSE
echo "== data the server reads"
copy_tracked data/graph data/explorer data/gazetteer data/seeds/curated data/corpus_v1/manifest.json
rsync -a data/corpus_v1/records.jsonl.gz "$OUT/data/corpus_v1/"
rsync -a data/indexes/bm25_v1 "$OUT/data/indexes/"
echo "== result files (JSON only: the Ledger reads them; runs and judgements stay in git)"
git ls-files -z -- 'results/*.json' | rsync -a --from0 --files-from=- ./ "$OUT/"

echo "== site"
(cd web && npm ci --silent && npm run build --silent)
mkdir -p "$OUT/web" && rsync -a web/out "$OUT/web/"

echo "== dependencies (from uv.lock; PyTorch is installed separately as its CPU build)"
uv export --frozen --no-dev --no-hashes --no-emit-project --quiet \
  | grep -v -E '^(torch|triton|nvidia-)' > "$OUT/requirements.txt"
uv export --frozen --no-dev --no-hashes --no-emit-project --quiet \
  | sed -n -E 's/^torch==([^ ;]+).*/\1/p' | head -1 > "$OUT/torch_version.txt"
[ -s "$OUT/torch_version.txt" ] || { echo "no torch pin found in uv.lock"; exit 1; }

cp deploy/space/Dockerfile deploy/space/README.md "$OUT/"
printf '__pycache__/\n*.pyc\n' > "$OUT/.dockerignore"
echo "== done: $(du -sh "$OUT" | cut -f1) in $OUT"
