# deploy

| Path | What it holds |
| --- | --- |
| `space/Dockerfile` | The live demo's container: the FastAPI server, Java 21 for Lucene, and the static site, on port 7860 |
| `space/README.md` | The Hugging Face Space's card (its front matter configures the Space) |

`bash scripts/build_space.sh <folder>` assembles everything the container needs into a folder outside the
repository: the tracked code, the built site, the data the server reads (graph, explorer files, gazetteer, corpus
records, BM25 indexes) and the result files the Ledger lists. Test it locally, then upload it:

    docker build -t heritagerec-space <folder> && docker run --rm -p 7860:7860 heritagerec-space   # http://localhost:7860
    hf upload <user>/heritagerec <folder> . --repo-type space
