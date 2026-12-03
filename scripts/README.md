# scripts

| Script | What it does |
| --- | --- |
| `reproduce.sh` | One command for every result: the corpus build, the coverage audit, the dev runs, judging, evaluation and the interim report; a step whose inputs are missing is skipped with the reason |
| `build_corpus.sh` | Builds corpus v1 end to end, or rebuilds it from the saved raw responses |
| `run_dev_runs.sh` | The dev-split runs that run on the laptop: BM25, BM25+RM3, PageRank at hub powers 1, 0.5 and 0, and entity-expanded BM25 at three weights |
| `run_test_runs.sh` | The test-split runs the frozen analysis plan names (`cpu`, `gpu` or `all`); refuses to run until `docs/plan/analysis_plan.md` is committed |
| `evaluate_test.sh` | Pools and judges the test runs (with a spending cap), LambdaMART and re-pooling, every test of the frozen plan, and the two validation sheets |
| `audit_corpus.py` | Audits the conference-version corpus (scope, sources, duplicates) |
| `cleaning_report.py` | Writes the cleaning report from the audit and the author's checks |
| `probe_counts.py` | Count-only probe of every candidate source, run before any collector |
| `create-release.sh`, `reindex_pipeline.py`, `verify_splits.py` | Conference-version tooling |

Run Python scripts with `uv run python scripts/<name>.py`.
