# 0012: Hugging Face Spaces demo with path explanations and a graph explorer

- Status: accepted (author, 2026-11-22); design and framework in decision 0025
- Date: 2026-11-19

## Context

Reviewers and readers should be able to try queries and see why each result was
returned. The repo already has a FastAPI backend, a Next.js frontend and a
Streamlit app, from the conference version.

## Options considered

| Option | For | Against |
| --- | --- | --- |
| A. No demo | No work | Explanations stay abstract |
| B. Hugging Face Spaces demo with path explanations | Free hosting; reviewers try queries | Must fit the free tier's memory |
| C. B plus a graph explorer (browse an entity's neighbourhood and paths) | Shows the graph itself, not only results | More front-end work |

## Decision

Option C. The demo shows ranked results with their path and signal explanations;
the explorer shows an entity's neighbours by edge layer and the path from a query
to a result. Every number it shows is read from release files, never written in
by hand.

## Framework

Settled in decision 0025: Next.js and FastAPI in one Docker image on Hugging
Face Spaces, with the free tier's memory checked against the index sizes.

## Consequences

- Moved from "proposed" to accepted in the specification (Section 10).

## Live demo on a Hugging Face Space (addendum, 4 December 2026)

The author accepted the hosted demo on 4 December 2026. The interface needs its Python server at run time (Lucene
search through Java, the graph, the corpus records), so a static host such as GitHub Pages cannot serve it.

| Option | For | Against |
| --- | --- | --- |
| A. Hugging Face Space, Docker, free CPU tier | Free; 16 GB memory and room for the indexes; the same place the dataset goes at release (0011) | Sleeps after inactivity, so the first visit after a pause waits while it wakes |
| B. A small cloud machine (Fly.io, Render, a VPS) | Always on | Paid at this memory size, or too little memory on free tiers for the indexes and Java |
| C. Screenshots and a recorded walkthrough only | Nothing to run | Not a demo: nothing a visitor can try |

Decision: A. One container serves the API and the static site from one origin (`python -m server --site web/out`,
port 7860). `scripts/build_space.sh` assembles the container's folder outside the repository from tracked code,
the built site, the data the server reads and the tracked JSON result files; `deploy/space/` holds the Dockerfile
and the Space's card. Dependencies come from `uv.lock`, with PyTorch's CPU build because pyserini imports it.

What goes public with it: corpus v1's records and BM25 indexes, which hold the documents' text under their sources'
licences (CC BY-SA 4.0, CC BY 4.0, CC0, public domain), each shown on its document page. This is the text the
release (0011) publishes anyway; the demo publishes nothing else.

## Hosting deferred (addendum, 4 December 2026, later)

Hugging Face now requires a paid PRO subscription for Docker Spaces on its CPU tier (the create call was refused on
4 December 2026), and the container needs about 1.2 GB of memory (measured with `docker stats`), more than the free
tiers of Render or Koyeb offer. Google Cloud Run's free tier would fit but needs a billing account and a large upload.
The author decided on 4 December 2026 not to host the demo for now. The container stays ready and tested: anyone can
run the full interface locally with one `docker run` (`deploy/README.md`), and the README shows it through
screenshots and a recorded tour. Hosting can be revisited at release.
