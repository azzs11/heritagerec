# Reproducing HeritageRec

Every number in the README and the reports is written by a script from files in this repository. This page says
what you need, what each stage costs, and which file each headline number comes from.

## Two paths

| Path | Command | Needs | What it rebuilds |
| --- | --- | --- | --- |
| Fast | `bash scripts/reproduce.sh --fast` or `docker run --rm heritagerec` | Python 3.12 and uv, or Docker; no network, no GPU, no API key | The test evaluation, the six primary tests, the findings report, its figures and the README's results block, from the committed runs and qrels. Fails, listing the differences, if any number differs from the committed one |
| Full | `bash scripts/reproduce.sh` | The saved raw responses (`data/raw/`, released on Zenodo, not in git), Java 21 for BM25 | The corpus, the graph, the coverage audit, the dev runs that need no GPU, judging-dependent reports and the interim report. Steps whose inputs are missing are skipped with the reason, never faked |

CI builds the Docker image and runs the fast path on every push (`.github/workflows/tests.yml`, job "Reproduce").

## Hardware and software used

- Apple M5, 16 GB memory, macOS 27.0; Python 3.12 managed by uv (`pyproject.toml`, `uv.lock`); Java 21 (Temurin) for
  Pyserini.
- The Docker image pins its base images (`python:3.12.8-slim`, `eclipse-temurin:21.0.5_11-jdk`), uv, and every Python
  package through `uv.lock`; PyTorch is installed as the CPU build of the locked version.

## Stages, in order, and what they need

| Stage | Command | Network or keys | Cached output you can use instead | Time |
| --- | --- | --- | --- | --- |
| Corpus and gazetteer | `bash scripts/build_corpus.sh` | Wikimedia, museum and Internet Archive APIs; `CONTACT_EMAIL` in `.env` | `data/raw/` (Zenodo): with it the build replays saved responses and makes no request | Hours on first collection; not timed for replay |
| Graph | `uv run python -m src.graph.core_graph` (in the corpus script) | none with `data/raw/` | `data/graph/core_v1/` (committed) | not timed |
| Queries | `notebooks/query_generation.ipynb`, then curation | Kaggle GPU | `data/queries/` (committed) | see decision 0021 |
| Dense encoding and search | `scripts/run_dev_runs.sh`, `scripts/run_test_runs.sh gpu` | a GPU or Apple MPS | the run files in `results/retrieval/runs/` (committed) | [costs](results/benchmark/costs_v1.md) |
| Translation | `notebooks/query_translation.ipynb` | Kaggle | `data/queries/translate_*` (committed) | see decision 0019 |
| Reranking | `src.retrieval.rerank` | a GPU or Apple MPS | committed run files | [costs](results/benchmark/costs_v1.md) |
| Judging | `scripts/evaluate_test.sh judge` | OpenRouter key (`OPENROUTER_API_KEY`) | `results/judging/*_judgements_v1.jsonl`, `data/qrels/` (committed) | [costs](results/benchmark/costs_v1.md) |
| Evaluation and reports | `scripts/evaluate_test.sh evaluate`, `src.benchmark.findings --readme` | none | — | the fast path, which covers part of it, is the quickest check |

Disk, measured on the laptop on 6 December 2026: `data/` 966 MB (of which `data/raw/` 326 MB), `results/` 102 MB,
the dense vectors outside the repository 1.5 GB. The Docker image adds the Python environment and a JDK.

## Where each headline number comes from

The README's results block is written by `src/benchmark/findings.py --readme` from the files below; nothing in it is
typed by hand, and the fast path checks it.

| README number | Script | File |
| --- | --- | --- |
| Queries scored, queries without a relevant document | `src/benchmark/evaluate.py` | `results/benchmark/test_v1/summary.json` |
| Pairs pooled and judged, runs pooled, judge model and cost | `src/benchmark/judging.py`, `src/benchmark/judge_api.py` | `results/judging/test_pool_v1.json`, `results/judging/test_judgements_v1.jsonl` |
| H1-H6: difference, Holm-adjusted p, verdict | `src/benchmark/primary.py` | `results/benchmark/primary_test_v1.json` |
| Best ranking and the baselines' nDCG@10, Recall@100 with and without the graph | `src/benchmark/evaluate.py` | `results/benchmark/test_v1/summary.json` |
| Hindi and Kannada against translate-then-search (H5) | `src/benchmark/evaluate.py`, `src/benchmark/primary.py` | `results/benchmark/test_translate_v1/summary.json` |
| Across scripts (S2) | `src/benchmark/reach.py` | `results/benchmark/reach_test_*.json` |
| Facts as graph structure against facts as text (S10) | `src/benchmark/evaluate.py` | `results/benchmark/test_facets_recall_v1/summary.json` |
| Seed-specificity router (post hoc) | `src/benchmark/seed_specificity.py` | `results/benchmark/seed_specificity_test_v1.json` |
| Every system's nDCG@10 and Recall@100 | `src/benchmark/evaluate.py` | `results/benchmark/test_v1/summary.json` |
| Graph statistics | `src/graph/core_graph.py` | `results/graph/core_v1.json` |
| Coverage rates | `src/coverage_audit/fill.py` | `results/coverage_audit/coverage_v1.json` |

## Notes

- The judge's labels are reproduced from the saved judgements, not by calling the judge again: a re-run of an API
  model is not guaranteed to give the same labels, so the saved ones are the record.
- The full path needs `data/raw/`, which is released with the dataset (decision 0011) rather than kept in git.
- Results marked post hoc or exploratory in their reports are reproduced by their own commands, listed in each
  report's header.
