# Contributing to HeritageRec

Thanks for looking. HeritageRec is a research study first, so the rules below exist to keep its results honest and
reproducible. They are short; please read them before opening a pull request.

## Setting up

```bash
uv sync                           # Python 3.12, all dependencies from uv.lock
uv run pre-commit install         # ruff on every commit
cp .env.example .env              # CONTACT_EMAIL is required by Wikimedia's API etiquette
cd web && npm ci                  # the site
```

Keyword search needs a Java 21 JDK (`JAVA_HOME` in `.env`). Without it, start the server with `--no-keyword`; the
graph, atlas and ledger still work.

## Before you open a pull request

```bash
uv run ruff check . && uv run ruff format --check .
uv run --group dev pyright
uv run --group dev pytest tests/
cd web && npm run typecheck && npm run lint && npm test && npm run e2e
```

CI runs the same checks on every push.

## How work is done here

- **A branch per change**, named `feature/`, `fix/`, `docs/`, `experiment/` or `refactor/`, merged with `--no-ff`
  after review. `main` always works.
- **Small commits** with a plain, imperative subject of 50 characters or fewer ("Add corpus audit script").
- **A decision record before a design choice.** New components get a short record in
  [`docs/decisions/`](docs/decisions/): the options, what comparable work used, a recommendation and the decision.
  Copy the shape of a recent one.
- **Comments say why, not what.** Every module opens with a docstring saying what it does, how to run it and what
  it writes.
- **Docs move with code.** README, data card and decision records are updated in the same branch as the code they
  describe.

## The rules that protect the results

- **No hand-typed numbers.** Results, docs, the site and the README read the files that scripts write. If you need
  a number somewhere new, make a script write it.
- **Metrics come from a library** (ir-measures or ranx), never hand-written.
- **The test split is sealed.** Tune on the development queries only. Anything run on test after the analysis plan
  was frozen goes into its deviations log and is labelled exploratory.
- **Raw before clean.** API responses are saved untouched; cleaning is a separate step.
- **No synthetic documents** in the archive, and nothing from `legacy/` used as evidence for a new claim.
- **Licences travel with the data.** Every record carries its source and licence; avoid NonCommercial models and
  data in the core.

## Reusing the benchmark

Queries, qrels (TREC format) and runs are in `data/queries/`, `data/qrels/` and `results/retrieval/runs/`.
[`src/benchmark/loader.py`](src/benchmark/loader.py) loads them as the dictionaries ranx accepts; its docstring
shows a five-line evaluation that reproduces the study's BM25 score. The relevance labels are LLM-judged and
validated against people on a sample; say so when you report results on them.
