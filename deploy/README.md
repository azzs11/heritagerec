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
