# results

| Folder | Contents | Made by |
| --- | --- | --- |
| `audit/` | Audit and cleaning report of the conference-version corpus | `scripts/audit_corpus.py`, `scripts/cleaning_report.py` |
| `probes/` | Count-only probes run before collecting: sources, neighbours, expansion; scope samples for hand checks | `scripts/probe_counts.py`, `src/corpus/*_probe.py`, `src/corpus/neighbour_select.py`, `src/corpus/class_list.py` |
| `collection/` | One report per collector: records looked at, kept, and left out with the reason | `src/corpus/*_collector.py` |
| `linking/` | Gazetteer counts, object-linking counts by layer, and the 200-link sample for the hand check | `src/corpus/gazetteer.py`, `src/corpus/link_objects.py` |
| `graph/` | Core graph statistics (nodes and edges by kind, type and relation, degrees, components, hubs); integrity constraints and their repairs (`constraints_v1`), and the repairs as a quality result (`repair_quality_v1`); the Neo4j export's counts | `src/graph/core_graph.py`, `src/graph/constraints.py`, `src/graph/repair_report.py`, `src/graph/neo4j_export.py` |
| `explorer/` | `images_v1.json`: objects with an open image per museum, and why the others have none. Explorer data counts: coordinates placed and why not, display hubs and their threshold, communities, input and output checksums; Commons photographs kept, left out and by licence (`entity_images_v1.json`) | `src/explorer/build.py` |
| `queries/` | Query generator trial (outputs, blind ratings, summary); benchmark generation outputs (`generation_v1/`); provisional coverage tiers; the curation and split report (`split_v1`) | `notebooks/`, `src/queries/` |
| `coverage_audit/` | Coverage audit (decisions 0031, 0032): the official lists checked against their own totals (`lists_v1`), the seeded sample (`sample_v1`), the author's matching sheet with Wikidata candidates, the coverage rates from the matches (`coverage_v1`), and the blind second pass on 10% of them (`recheck_v1`) | `src/coverage_audit/` |
| `judging/` | Pool reports (runs, depth, checksums), the judge's labels with rationales, and the pilot agreement with the author | `src/benchmark/judging.py`, `notebooks/relevance_judge.ipynb` |
| `interim/` | The 30 Nov interim checkpoint report, labelled interim, assembled from the files above | `src/benchmark/interim.py` |
| `features/` | Settings, counts and input checksums of each graph-feature table | `src/graph_retrieval/features.py` |
| `benchmark/` | One folder per evaluation: `summary.json` and `.md` (means, intervals, tests, unjudged counts, inputs with checksums) and `per_query.tsv` | `src/benchmark/evaluate.py` |
| `benchmark/primary_*`, `findings_test_v1` | The six primary tests with one Holm correction, and the findings report that the README's results are written from | `src/benchmark/primary.py`, `src/benchmark/findings.py` |
| `benchmark/sensitivity_*`, `error_analysis_*`, `seed_specificity_*`, `costs_v1` | Post hoc, exploratory: H1-H6 at other relevance levels; where the graph wins and loses; the seed-specificity router (rule fitted on dev, decision 0046); what the study cost and how fast it answers | `src/benchmark/sensitivity.py`, `error_analysis.py`, `seed_specificity.py`, `costs.py` |
| `retrieval/` | Index statistics, dense encoding reports (`dense_<model>_v1.json`: model revision, truncation counts, chunk checksums), and TREC run files of each retrieval system on the dev and test queries | `src/retrieval/` |
| `evaluation_report.json` | Conference-version evaluation, superseded (see `legacy/`) | — |

Every report names the commit and date that built it. Start with
[`benchmark/findings_test_v1.md`](benchmark/findings_test_v1.md).
