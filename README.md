# HeritageRec

[![CI](https://github.com/azzs11/heritagerec/actions/workflows/tests.yml/badge.svg)](https://github.com/azzs11/heritagerec/actions/workflows/tests.yml)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache_2.0-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![Languages: English, Hindi, Kannada](https://img.shields.io/badge/queries-English_%C2%B7_%E0%A4%B9%E0%A4%BF%E0%A4%A8%E0%A5%8D%E0%A4%A6%E0%A5%80_%C2%B7_%E0%B2%95%E0%B2%A8%E0%B3%8D%E0%B2%A8%E0%B2%A1-orange.svg)

Search the archive in Hindi for the Mughal fort at Agra (मुगल किला आगरा), and the text search quietly starts
looking for every passage that says *if*.

That's because Lucene's Hindi stemmer cuts आगरा (Agra) and अगर ("if") down to the same stem. Words can't tell the
city from the conjunction. Wikidata can: Agra is one item with one identifier, in English, Hindi and Kannada alike,
joined by recorded facts to the places, people and periods around it.

So this project asks one question, and answers it with a frozen plan, a sealed test set and every number traceable
to a file:

> **When people search for India's heritage, in English, Hindi or Kannada, does following a graph of facts find
> better documents than reading the words?**

![A tour of the interface: a question in two lenses, the working behind a result, a Hindi query, the graph, the atlas and the results](docs/images/tour.gif)

## The short answer

**Not on its own, but together with text, yes.** Graph retrieval alone ranks below plain BM25. Added to text
search, it finds relevant documents that text misses (above all documents written in a different language from
the question), and the best ranking of all is a combination that includes it. And, found after the fact: how
*specific* a question's starting points in the graph are tells you in advance when to trust the graph over BM25.

Everything between the two lines below is written by a script from the evaluation files, never by hand.

---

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

---

**What these results don't show.** The labels come from one LLM judge, checked against people on development
queries; the blind 15-query validation by two people on the test set is still being completed. The corpus is the
one Wikidata and the chosen sources describe, so thinly documented heritage is under-represented (measured below).
And the questions were written by a model from descriptions of real searchers, then curated by hand.

## Why you can trust these numbers

- **The plan came first.** Six hypotheses, their measures, tests and the Holm correction were committed in
  [`docs/plan/analysis_plan.md`](docs/plan/analysis_plan.md) on 2 December 2026, before any test query was run.
  Everything done after that is dated in its deviations log and labelled exploratory.
- **The test set was used once.** Every choice (seeds, fusion, reranker, the router's threshold) was made on the
  development questions.
- **The comparison is fair.** Text gets every advantage the graph has: entity-expanded BM25, translate-then-search
  for Hindi and Kannada, and the same Wikidata facts written into the passages as text. The graph holds recorded
  facts only, never "these texts look alike" edges.
- **The judge is checked.** Relevance is labelled 0 to 3 by an open-weight LLM with a fixed UMBRELA-style prompt,
  and its agreement with people is measured on blind samples.
- **No number is typed by hand.** Metrics come from [ir-measures](https://ir-measur.es); reports, figures, the
  website and this README read the files the scripts wrote, and each names the commit that built it.
- **Every choice is on record.** [`docs/decisions/`](docs/decisions/) holds one short record per design decision:
  the options, what similar work used, and why one won, including the negative results.

## The blind spot it measures on itself

A graph built from Wikidata only knows what Wikidata knows. So about 300 entries from official monument lists
(the Archaeological Survey of India, state lists, UNESCO) were matched to Wikidata by hand, with a blind second
pass. Many protected monuments *have* an item, but plenty of those items are nearly empty: no description, no
Hindi or Kannada label, no article. So every result is also reported by how well its target is covered
([decision 0031](docs/decisions/0031-coverage-and-selection-bias.md),
[rates with intervals](results/coverage_audit/coverage_v1.md)).

## What's inside

| | |
| --- | --- |
| **The archive** | Wikipedia in English, Hindi and Kannada, plus The Met, the Cleveland Museum of Art, the Art Institute of Chicago, the Wellcome Collection and public-domain books from the Internet Archive ([data card](docs/data_card.md)) |
| **The graph** | Wikidata statements only, with integrity checks and a budgeted hand repair ([stats](results/graph/core_v1.md), [repair quality](results/graph/repair_quality_v1.md)); also loadable into Neo4j. A post hoc check asks whether cheap features of a flagged violation tell real errors from false alarms, and how many errors a different review order would have found within the same budget ([repair difficulty](results/graph/repair_difficulty_v1.md), exploratory, one reviewer, 50 rows). Every edge records the Wikidata statement, revision and saved response it came from, and any repair, in W3C PROV-O ([decision 0049](docs/decisions/0049-edge-provenance.md)); each entity also gets a five-line provenance summary ([the 20 most-linked](results/graph/provenance_summaries_v1.md)) |
| **Systems** | BM25 and RM3 per language, entity-expanded BM25, translate-then-search, four dense models (MiniLM ×2, e5, BGE-M3), personalised PageRank, reciprocal rank fusion, a cross-encoder and LambdaMART |
| **The benchmark** | Questions in three languages and four kinds, split into development and test, with graded relevance labels in TREC format |
| **The interface** | Search with the text and graph lenses side by side, a graph explorer, an atlas, a Lab where the system shows where it breaks, and a Ledger that traces every number to its file |

<p>
  <img src="docs/images/case-belur.png" width="49%" alt="Cases: Hoysala temples at Belur, read by the text lens and the graph lens side by side">
  <img src="docs/images/results-test.png" width="49%" alt="The Results page: the six primary tests on the test questions">
</p>

## Try it

You need [uv](https://docs.astral.sh/uv/), Node.js and, for keyword search, a Java 21 JDK (`JAVA_HOME` in `.env`).

```bash
git clone https://github.com/azzs11/heritagerec.git && cd heritagerec
uv sync
cp .env.example .env              # set CONTACT_EMAIL: Wikimedia asks API clients to identify themselves
uv run python -m server           # the server, on http://127.0.0.1:8000
cd web && npm ci && npm run dev   # the site, on http://localhost:3000
```

Then open **Cases** and ask about *Hoysala temples Belur*, or start from the five-minute tour in the site's Guide.
Prefer Docker? One container runs the whole interface: see [`deploy/README.md`](deploy/README.md).

<details>
<summary><b>Reproduce every number (no GPU, no API calls)</b></summary>

The runs and judgements are committed, so the evaluation rebuilds on a laptop:

```bash
bash scripts/evaluate_test.sh evaluate   # every test evaluation, the primary family, the secondary and post hoc reports
uv run python -m src.benchmark.findings --split test --readme   # the findings report, figures and this README's results
```

The runs themselves come from `scripts/run_test_runs.sh` (a laptop GPU for dense search and the reranker) and the
labels from `scripts/evaluate_test.sh judge` (an API judge with a spending cap). Rebuilding the archive from
scratch is `bash scripts/build_corpus.sh`: hours on first run, then it replays the saved responses.
</details>

<details>
<summary><b>Run the checks</b></summary>

```bash
uv run --group dev pytest tests/        # Python tests
uv run --group dev pyright              # types: the evaluation code and the server
cd web && npm test && npm run e2e       # site unit tests; every page at desktop and phone width, with axe
```

CI runs lint, types, tests with coverage, the site build and the browser suite on every push.
</details>

## See the graph in Neo4j

![Neo4j Browser: the Chennakesava Temple at Belur and its ties, Hampi with its Hindi and Kannada articles, and the shortest chain of facts from Belur to Konark](docs/images/neo4j.gif)

The same graph the study searches loads into Neo4j with one command (Docker only, no install):

```bash
bash scripts/neo4j_local.sh        # imports the graph, starts Neo4j, prints the node and relationship counts
```

Open http://localhost:7474, leave the password empty and click **Connect**, then paste a query from
`data/graph/neo4j_v1/examples.cypher` (the script writes it) and press Cmd/Ctrl+Enter. Watch the last
query in the video: the shortest chain of facts from Belur to Konark runs through two *centuries*, the kind of hub
the error analysis blames when graph retrieval loses. Every relationship keeps its layer, so a query can stay on the
core Wikidata layer the results use ([counts](results/graph/neo4j_v1.md)). Stop it with
`bash scripts/neo4j_local.sh stop`.

## Artifact

- **Availability:** code, benchmark, runs, judgements and results in this repository; the full corpus snapshot and
  raw responses go to Zenodo at release (DOI: to be added when the release is published).
- **Licence:** Apache 2.0 for the code; each document keeps its source's licence ([data card](docs/data_card.md)).
- **Reproduce:** `bash scripts/reproduce.sh --fast` (or `docker build -t heritagerec . && docker run --rm heritagerec`)
  re-evaluates the test split from the committed runs and labels and fails if any number differs from the one
  committed. What each stage needs, and where every headline number comes from: [`REPRODUCE.md`](REPRODUCE.md).

## Find your way around

| Path | What it holds |
| --- | --- |
| [`src/corpus/`](src/corpus/) | Building the archive: entity lists, collectors, gazetteer, linking, snapshot, data card |
| [`src/graph/`](src/graph/), [`src/graph_retrieval/`](src/graph_retrieval/) | The Wikidata graph and its checks; PageRank, the query linker, graph features |
| [`src/retrieval/`](src/retrieval/) | BM25, dense models, fusion, the reranker, LambdaMART |
| [`src/queries/`](src/queries/), [`src/benchmark/`](src/benchmark/) | The questions; judging, evaluation and every report |
| [`server/`](server/), [`web/`](web/) | The interface: a FastAPI server and a static Next.js site |
| [`docs/`](docs/) | The [specification](docs/plan/specification.md), [analysis plan](docs/plan/analysis_plan.md), [decisions](docs/decisions/), [data card](docs/data_card.md), [related work](docs/related_work.md) |
| [`results/`](results/) | Every generated report; start with the [findings](results/benchmark/findings_test_v1.md) |
| [`legacy/`](legacy/) | The superseded conference version, kept for the record and never used as evidence |

Want to evaluate your own system on the benchmark? [`src/benchmark/loader.py`](src/benchmark/loader.py) loads it for
[ranx](https://github.com/AmenRa/ranx) in five lines. Want to contribute? Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## Data, licence and citation

The code is under the [Apache License 2.0](LICENSE). Documents keep their sources' licences (CC BY-SA 4.0, CC BY
4.0, CC0 or public domain), recorded on every record and summarised in the [data card](docs/data_card.md). At the
v2.0.0 release the full snapshot and raw responses go to Zenodo with a DOI and the benchmark to Hugging Face; the
manifest in this repository (record counts and SHA-256 checksums) lets anyone check a downloaded copy.

<!-- Add the paper and the Zenodo DOI here at release. -->
**Author:** Akchhya Singh. This study is a rebuild of the conference version (ICICACS 2026, tag
[`v0-icicacs-2026`](https://github.com/azzs11/heritagerec/tree/v0-icicacs-2026)) by Aryan Anand and Akchhya Singh,
whose code is kept in [`legacy/`](legacy/). How to cite the software: [`CITATION.cff`](CITATION.cff).
