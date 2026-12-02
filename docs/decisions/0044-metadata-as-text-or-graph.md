# 0044: The same facts as text or as graph structure

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026); design. Workstream W7 (specification Section
10, Phase 1b). Secondary hypothesis S10 in the analysis plan.

## Why

The graph's dev advantage is reach (H2, H3). A sceptic can ask whether the graph is needed at all: the same facts
(where, when, what kind) could be written into each document's text and searched by a dense model. If that
reaches as much, the advantage is the facts, not the structure.

## Design

- **Facet text**: for each document, its region (the state it is located in, through the core graph), its periods
  (century nodes) and its types (type layer, decision 0042), written in English, e.g. "Region: Karnataka. Period:
  12th century. Type: Hindu temple." Prefixed to every passage of the document. No other text changes.
- **Runs**: BGE-M3 re-encoded with the prefixes (`dense.py`, a separate embedding folder; about 2-3 hours on the
  laptop GPU), searched with the same queries; fusion with BM25 as for the other runs.
- **Compare** on NDCG@10 and Recall@100: text-only fusion; text + facet-prefixed dense; text + PPR with region and
  period seeds (0039); all three.

Enriching passage representations with metadata is prior work cited in the paper. What this study adds is the
controlled comparison of one set of facts used two ways, on the same queries and judgements.

## Result on dev, 2 December 2026

BGE-M3 was re-encoded over `passages_facets_v1` (281,110 of 282,274 passages prefixed; vectors outside the repo,
report in `results/retrieval/dense_bge_m3_facets_v1.json`) and searched with the dev queries
(`bge_m3_all_facets_dev_v1`). Fusions: `rrf_facets_dev_v1` (BM25 + facet dense) and `rrf_facets_rp_hub0_dev_v1`
(BM25 + facet dense + PageRank with region and period seeds). New top-10 documents were pooled and judged (108
pairs) before scoring; the evaluations are `results/benchmark/dev_facets_v1` (NDCG@10), `dev_facets_recall_v1` and
`dev_facets_vs_graph_v1` (Recall@100).

What dev shows (numbers in those files):

- Facts as text help the dense model a little on both measures, not significantly.
- On reach, fusion with PageRank and fusion with the facet-text dense run do not differ significantly; the two
  together reach the most of any run, significantly more than the facet-text fusion and, not significantly, more
  than the graph fusion. On dev, text and structure look complementary rather than interchangeable.
- The facet-text runs surfaced relevant documents no earlier run had in its top 10 (one more dev query now has a
  relevant document). That raised every run's Recall@100 denominator, so the graph fusion's reach gain over text
  fusion (H2, H3) is smaller on dev than before these runs. The test pool includes the facet runs from the start,
  so the test comparison does not carry this pooling effect.

S10 in the frozen analysis plan tests this on the test split; the facet runs are pooled there with the rest.
