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
