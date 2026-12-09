# deploy

| Path | What it holds |
| --- | --- |
| `space/Dockerfile` | The interface in one container: the FastAPI server, Java 21 for Lucene, and the static site, on port 7860 |
| `space/README.md` | The card a Hugging Face Space would use (its front matter configures the Space) |

The demo is not hosted for now (decision 0012, addendum of 4 December 2026), but the container is built and tested
and runs anywhere Docker does. `bash scripts/build_space.sh <folder>` assembles everything it needs into a folder
outside the repository: the tracked code, the built site, the data the server reads (graph, explorer files,
gazetteer, corpus records, BM25 indexes) and the result files the Ledger lists. Then:

    docker build -t heritagerec <folder>
    docker run --rm -p 7860:7860 heritagerec          # the whole interface on http://localhost:7860

It needs about 1.2 GB of memory. To host it later on a Hugging Face Space (Docker SDK, a paid tier at present):

    hf upload <user>/heritagerec <folder> . --repo-type space

## Runtime image

The service image is the `runtime` target of the root `Dockerfile`: the FastAPI server and the static site in one
process on port 8080, with the Temurin 21 JRE, run as a non-root user. It holds code, the site and the tracked data
only; the corpus snapshot, passages and BM25 indexes are private and never in an image built from this repository
(`.dockerignore`).

    docker build --target runtime --build-arg GIT_SHA=$(git rev-parse HEAD) -t heritagerec:runtime .
    docker run --rm -p 8080:8080 heritagerec:runtime      # http://localhost:8080; search answers 503 without the data
    docker run --rm -p 8080:8080 \
      -v $PWD/data/corpus_v1/records.jsonl.gz:/app/data/corpus_v1/records.jsonl.gz:ro \
      -v $PWD/data/indexes:/app/data/indexes:ro heritagerec:runtime   # with the private data: search runs

**Size and cold start:** [`results/deploy/image_v1.md`](../results/deploy/image_v1.md) (all runs in
[`image_v1.json`](../results/deploy/image_v1.json)). The CI job "Image (runtime)" builds the image and writes these
files with `scripts/image_report.py`; no figure is typed in by hand. To measure on your own machine:

    python scripts/image_report.py heritagerec:runtime --runs 5 [--data .]
