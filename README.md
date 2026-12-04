# HeritageRec

Ask the archive, in Hindi, about the Mughal fort at Agra (मुगल किला आगरा), and the text search quietly starts
looking for every passage that says *if*.

![The Lab, run live: Lucene's Hindi stemmer cuts आगरा (Agra) and अगर ("if") to the same stem](docs/images/lab-agra.png)

Lucene's Hindi stemmer cuts आगरा (Agra) and अगर ("if") down to the same stem, so a search that reads words
can't tell the city from the conjunction. Wikidata can: Agra is one item, with one identifier, in English, Hindi
and Kannada alike, joined by recorded facts to the places, people and periods around it.

HeritageRec is a study of that difference:

> **When people search for India's heritage, in English, Hindi or Kannada, does following a graph of facts find
> better documents than reading the words?**

## What it found

Short answer: **not on its own, but together with text, yes.** Graph retrieval alone ranks below plain BM25. Added
to text search, it finds relevant documents that text misses, above all documents written in another language than
the question, and the best ranking of all is a combination that includes it. Post hoc, a measure known before retrieval (how
specific the query's starting points in the graph are) tells when to trust the graph over BM25. Every claim below was fixed in a
frozen analysis plan before the test queries were run once.

<!-- results:start -->
Test split: 158 queries scored (32 had no document judged relevant), 16,225 (query, document) pairs pooled from 31 runs and judged by google/gemma-4-31b-it for $3.59 in total. Built by `src/benchmark/findings.py` from the evaluation files; the full report is [`results/benchmark/findings_test_v1.md`](results/benchmark/findings_test_v1.md).

| | Hypothesis (frozen analysis plan) | Difference | p (Holm) | Verdict |
| --- | --- | --- | --- | --- |
| H1 | Graph retrieval alone ranks differently from BM25 (two-sided; dev suggests lower) | -0.094 (nDCG@10) | 0.002 | differs: graph lower |
| H2 | Adding graph retrieval to text fusion finds more relevant documents | +0.094 (R(rel=2)@100) | 0.001 | supported |
| H3 | The reach comes from the graph's structure, not only from knowing the entities | +0.056 (R(rel=2)@100) | 0.004 | supported |
| H4 | The best combination ranks better than the best single text system | +0.117 (nDCG@10) | 0.001 | supported |
| H5 | On Hindi and Kannada queries, a graph-including system beats translate-then-search | +0.083 (nDCG@10) | 0.021 | supported |
| H6 | Graph retrieval's gap to text depends on the kind of query: it is smaller on queries with a target entity than on queries without one | +0.188 (nDCG@10) | 0.004 | supported |

![Primary hypotheses with 95% intervals](docs/figures/primary_test_v1.svg)

Best ranking: **LambdaMART with graph features**, nDCG@10 0.667 [0.639, 0.695], against BM25's 0.446 and BGE-M3's 0.524. Graph retrieval alone ranks below BM25, but inside a fusion it reaches more relevant documents: Recall@100 0.816 with the graph against 0.723 without. (LambdaMART is trained by 5-fold cross-validation on the test labels, split by query, as the plan sets out.)

Two secondary results stand out. Across scripts: of the relevant documents written in another language than the query, the fusion's top 100 holds 0.266 without the graph and 0.454 with it (S2, p < 0.001). And the same Wikidata facts reach more as graph structure than written into the passages as text: Recall@100 +0.098 (S10, p Holm < 0.001).

![Every system's nDCG@10](docs/figures/systems_test_v1.svg)

![Recall@100: what each fusion reaches](docs/figures/reach_test_v1.svg)

Post hoc, exploratory (decision 0046): how many documents sit one step from a query's seeds, known before anything is retrieved, predicts when the graph beats BM25 (Spearman -0.28, p 0.001). A router fitted on the development queries sends 32 of 158 test queries to the graph and the rest to BM25, and ranks above BM25: nDCG@10 +0.032 [+0.009, +0.058], p Holm 0.008 ([report](results/benchmark/seed_specificity_test_v1.md)).
<!-- results:end -->

What these results do not show: the labels come from one LLM judge, checked against people on development queries
and, for the test set, on a blind 15-query validation by two people that is still being completed; the corpus is
the one Wikidata and the chosen sources describe, so thinly documented heritage is under-represented (measured
below); and the queries were written by a model from descriptions of real searchers, then curated by hand.

## How it was tested

- **One question, a frozen plan.** Six primary hypotheses, their measures, tests and the Holm correction were
  committed in [`docs/plan/analysis_plan.md`](docs/plan/analysis_plan.md) on 2 December 2026, before any test
  query was run. Every change after that is dated in its deviations log, with its effect on the results.
- **A sealed test set.** The benchmark's queries were split into development and test; every system choice
  (which seeds, which fusion, which reranker) was made on development queries only.
- **Controls that make the comparison fair.** Entity-expanded BM25 (text that knows the same entities the graph
  knows), translate-then-search for the Hindi and Kannada queries, and the same facts written as text instead of
  graph structure. The graph holds only Wikidata facts, never "these texts look alike" edges.
- **A judge that is checked.** Relevance is labelled 0 to 3 by an open-weight LLM with a fixed, UMBRELA-style
  prompt; its agreement with people is measured on blind samples and reported in every form the literature uses.
- **Every number from a file.** The results above are written into this README by
  [`src/benchmark/findings.py`](src/benchmark/findings.py) from the evaluation outputs; metrics come from
  ir-measures; every report names the commit that built it.
- **Every choice on record.** [`docs/decisions/`](docs/decisions/) holds one record per design decision, with the
  options weighed and why one won, including the negative results.

## The blind spot it measures on itself

A graph built from Wikidata can only know what Wikidata knows. So the study checks how much that is: a sample of
entries from official monument lists (the Archaeological Survey of India, Karnataka, Madhya Pradesh, UNESCO) was
matched to Wikidata by hand, and a blind second pass re-checked part of it.

Plenty of protected monuments *have* a Wikidata item, but many of those items are nearly empty: no description, no
label in Hindi or Kannada, no Wikipedia article in any language. So every result is also reported by how well its
target is covered, and the benchmark holds extra questions about thinly described places
([decision 0031](docs/decisions/0031-coverage-and-selection-bias.md)). Rates, with their intervals:
[`results/coverage_audit/coverage_v1.md`](results/coverage_audit/coverage_v1.md); second-pass agreement:
[`results/coverage_audit/recheck_v1.md`](results/coverage_audit/recheck_v1.md).

## What is in it

| Piece | What it is |
| --- | --- |
| **The archive** | Corpus v1, the study corpus ([decision 0045](docs/decisions/0045-study-corpus.md)): Wikipedia in English, Hindi and Kannada, plus The Met, the Cleveland Museum of Art, the Art Institute of Chicago, the Wellcome Collection and public-domain books from the Internet Archive. Counts are in the generated [data card](docs/data_card.md). |
| **The knowledge graph** | Built from Wikidata statements only, with integrity checks and a budgeted hand repair ([decision 0043](docs/decisions/0043-graph-repair-and-retrieval.md)). Statistics: [`results/graph/core_v1.md`](results/graph/core_v1.md). |
| **Text systems** | BM25 and BM25+RM3 per language, entity-expanded BM25, translate-then-search. |
| **Dense systems** | Two MiniLMs, multilingual-e5-large and BGE-M3 (dense, sparse and multi-vector together). |
| **Graph systems** | Personalised PageRank from the entities, regions and periods a question names, with hubs (a whole century, a whole country) down-weighted. |
| **Combinations** | Reciprocal rank fusion, a cross-encoder reranker (bge-reranker-v2-m3) and LambdaMART with graph features. |
| **The benchmark** | Questions in three languages and four kinds (keyword, entity, concept, complex), written by a model from descriptions of real searchers (a teacher, a pilgrim, a researcher) and curated by hand; split into development and test. |
| **The interface** | A FastAPI server and a static Next.js site: search with the text and graph lenses side by side, a graph explorer, an atlas, a Lab where the system tests itself, and a Ledger that traces every number to its file and commit. |

![The home page: one question seen as two rankings, a map, a neighbourhood in the graph, and the words the text lens actually searches for](docs/images/doors-hoysala.png)

## The rules it keeps

- **Every number is read from a file a script wrote.** Nothing is typed in by hand, on the site or in the paper.
- **Raw before clean.** Every API response is saved untouched before it is used, so a rebuild makes no requests
  and gives a byte-identical snapshot.
- **Nothing synthetic in the archive.** No generated or machine-translated documents. The benchmark's questions
  are model-written and hand-curated, and that is disclosed wherever they are used.
- **A model's judgement is checked by a person**, with the agreement reported.
- **Not built means not built.** A missing part says so, with its reason, rather than showing a placeholder.

## Run it yourself

It runs on an ordinary laptop. The GPU jobs (encoding, translation, judging) live in `notebooks/` and run on
free Kaggle or Colab GPUs; only their results come back.

You need Python 3.12+ with [uv](https://docs.astral.sh/uv/), Node.js with npm, and a Java 21 JDK for the search
indexes (set `JAVA_HOME` in `.env`).

```bash
git clone https://github.com/azzs11/heritagerec.git
cd heritagerec
uv sync
cp .env.example .env              # set CONTACT_EMAIL: Wikimedia asks API clients to identify themselves

uv run python -m server           # the interface's server, on http://127.0.0.1:8000
cd web && npm ci && npm run dev   # the interface, on http://localhost:3000
```

To rebuild the archive from scratch, run `bash scripts/build_corpus.sh`. A first run downloads from the public
APIs and takes several hours; later runs replay the saved responses. Re-downloading later gives a different
archive (articles and catalogues change), so the frozen snapshot, not a fresh run, is the reference version.

To rebuild the results from the committed runs and judgements, with no GPU and no API calls:

```bash
uv run python -m src.benchmark.evaluate --help                  # one evaluation; scripts/evaluate_test.sh runs them all
uv run python -m src.benchmark.findings --split test --readme   # the findings report, the figures and this README's results
```

The test runs themselves come from `scripts/run_test_runs.sh` (a laptop GPU for the dense models and the
reranker) and their judging from `scripts/evaluate_test.sh` (an API judge, with a spending cap).

### Explore the graph in Neo4j

The study reads its graph from the files in `data/graph/`, never from a database, but the identical graph can be
loaded into Neo4j 5 for Cypher queries (decision 0029). Every relationship keeps its layer, so a query can stay on
the core Wikidata layer that the headline results use; node and relationship counts are in
[`results/graph/neo4j_v1.md`](results/graph/neo4j_v1.md).

```bash
uv run python -m src.graph.neo4j_export   # writes data/graph/neo4j_v1/: CSVs, import.sh, schema.cypher, examples.cypher
# In Neo4j Desktop: stop an empty database, open its terminal, then
sh data/graph/neo4j_v1/import.sh data/graph/neo4j_v1
# Start the database, run schema.cypher (indexes, including a name search across English, Hindi and Kannada),
# then try examples.cypher: a temple's ties, documents near a place, the shortest chain of facts between two sites.
```

Check it with `uv run --group dev pytest tests/` and, in `web/`, `npm test` and `npm run e2e`. The end-to-end
suite runs every page at desktop and phone width against the real data and fails on any serious or critical
accessibility violation (axe).

## Where things are

| Path | What it holds |
| --- | --- |
| `src/corpus/` | The archive: entity lists, collectors, gazetteer, linking, snapshot, data card |
| `src/graph/`, `src/graph_retrieval/` | The Wikidata graph; PageRank, the query linker and graph features |
| `src/retrieval/` | BM25 and BM25+RM3 per language, entity-expanded BM25, dense baselines, fusion, the reranker, LambdaMART |
| `src/queries/` | The benchmark's information-need grid, generation, curation, split and coverage tiers |
| `src/benchmark/` | The judge's prompt, pools, human validation, evaluation (ir-measures), the tier analysis |
| `src/coverage_audit/` | Official monument lists against Wikidata (decisions 0031, 0032) |
| `notebooks/` | The runs that need a GPU (Kaggle or Colab): query generation, judging, dense encoding, translation, reranking |
| `server/`, `web/` | The interface: a FastAPI server and a static Next.js site ([`web/README.md`](web/README.md)) |
| `docs/` | The [specification](docs/plan/specification.md), decision records, data card, data notes |
| `results/` | Every generated report, each naming the commit that built it |
| `legacy/` | The superseded conference version, kept for traceability and never used as evidence |

## Data availability

At the v1.0 release, the full snapshot and the raw responses go to Zenodo with a DOI, and the benchmark to
Hugging Face. The repository holds the code, the data card and the manifest (record counts and SHA-256 checksums
of the snapshot and of every raw file), so any downloaded copy can be checked against it.

## Licence

The code is released under the [Apache License 2.0](LICENSE). The documents keep the licences of their sources
(CC BY-SA 4.0, CC BY 4.0, CC0 or public domain), recorded on every record and summarised in the
[data card](docs/data_card.md). On the site, every document page offers its text and record with the licence
written in, and a ready-made citation.

## Citation

<!-- Add the paper and the Zenodo DOI here at release. -->

To be added at release.

## Authors

<!-- Confirm the author list and order with the co-authors. -->

Akchhya Singh, with Aryan Anand and the co-authors of the conference version.
