# data

| Folder | Contents | In git |
| --- | --- | --- |
| `seeds/` | Entity lists for corpus v1 (`seeds_v1.csv`, `asi_remainder_v1.csv`, `neighbours_v1.csv`, `class_list_v1.csv`), the seed report, and the hand-scan files in `curated/` | Yes |
| `corpus_v1/` | `manifest.json` (snapshot and raw-file checksums), `links_v1.jsonl.gz` (object entity links), a record sample; the snapshot itself is rebuilt locally or downloaded at release | Partly |
| `corpus_v1/staging/` | One file of validated records per collector, before the snapshot | No (rebuilt) |
| `gazetteer/` | `gazetteer_v1.jsonl.gz`: Wikidata labels and aliases (en, hi, kn) by entity type, used for linking | Yes |
| `graph/core_v1/` | Core Wikidata graph (decision 0020): `nodes.jsonl.gz` and `edges.tsv.gz` (source, relation, target, layer, origin, revision); later edge layers add rows with their own layer | Yes |
| `explorer/v1/` | What the interface draws (decision 0025): `nodes.jsonl.gz` (degree, display hub, community, coordinates per graph node), `communities.json.gz`, and `images.jsonl.gz` (open-licence image links and credit lines of Met and Cleveland objects, never the images themselves); rebuilt from the graph and the raw responses; `entity_images.jsonl.gz`: Commons photographs of entities, with credit and licence (decision 0034) | Yes |
| `queries/` | Grid cells (`generator_trial_cells_v1.jsonl`, `benchmark_cells_v1.jsonl`); the author's curation sheet (`curation_v1.csv`), reserve requests, and the final queries with their dev and test files | Yes |
| `judging/` | Judge input pools (`dev_pool_v1.jsonl`: query, title, cut text, runs and ranks per pair) and the author's blind pilot sheet | Yes |
| `qrels/` | TREC qrels from the LLM judge (`dev_v1.qrels`) | Yes |
| `features/` | Graph features of (query, candidate) pairs for learning to rank (decision 0036) | Yes |
| `rerank/` | Each dev query's fused top 50, the list the reranker notebook reads | Yes |
| `passages/` | `manifest_v1.json`: passage settings, counts and the SHA-256 of `passages_v1.jsonl.gz` (150-word passages shared by every retrieval system, rebuilt from the snapshot) | Manifest only |
| `indexes/` | Lucene indexes for BM25, one per language, rebuilt from the passages | No |
| `coverage_audit/lists_v1/` | The official monument lists of the coverage audit (decision 0032), one row per entry: `asi_cpm.csv` (ASI centrally protected), `karnataka_state.csv`, `mp_state.csv`, `unesco_ich_india.csv`; rebuilt from the raw lists by `src.coverage_audit.lists` | Yes |
| `raw/` | Every API response, saved untouched and gzipped, named by a hash of the request | No (archived on Zenodo at release) |
| `balanced/`, `classified/` | The conference version's corpus, superseded by corpus v1; still read by `scripts/audit_corpus.py` and `scripts/cleaning_report.py`, whose audit motivated corpus v1 | Yes |

How corpus v1 is built: `bash scripts/build_corpus.sh` (see the top-level README). What each
number means: [`docs/data_card.md`](../docs/data_card.md). Every hand change:
[`docs/data_notes.md`](../docs/data_notes.md).
