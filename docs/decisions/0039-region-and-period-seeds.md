# 0039: Region and period seeds for the graph runs

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026), dev only; to be settled before the analysis
plan is frozen.

## What was found

The first full dev evaluation (decision 0022, addendum of 2 Dec) left 14 of 48 dev queries without any pair
judged 2 or higher, and PPR far below BM25. A diagnostic deeper pool (`judging deep`, `results/judging/dev_deep_v1.md`)
and the seeds file showed why the graph runs failed:

- The grid (decision 0021) names a region and a period in most queries ("North-East India inscriptions coins
  1800-1947"). The gazetteer linker finds neither. It links the word "India" to Q668 and stops, so for many dev
  queries the only seed was India, the largest hub, and the walk ranked documents by popularity. Where the linker
  found a specific entity, PPR was close to BM25; where the only seed was India, it was near zero.
- No run ranked the corpus's North-East documents that mention coins (Ahom dynasty, Kamarupa and others) in its
  top 100 for that query: the query says "North-East India", the documents say Assam, Ahom or Manipur.

## Options

| Option | What it does | For | Against |
| --- | --- | --- | --- |
| A. Regions and periods (chosen) | Region phrases seed the region's member states (Wikidata "has part", P527); periods seed the graph's century nodes; India is never a seed | Tests the graph on the information the grid actually puts in queries; both links are sourced (Wikidata, the graph's own century nodes) | Wikidata's member lists have quirks (West India lists Karnataka; North India lists West Bengal, Maharashtra and Goa); century nodes are large hubs |
| B. Regions only | As A without periods | Isolates the region effect | Leaves the period, half of most grid queries, unused |
| C. Fallback to BM25 | When India is the only seed, PPR returns BM25's list | Shows the ceiling of the current linker | Does not test the graph further |
| D. Leave it | Report the finding as a limitation | No change | RQ1 would compare text with a graph that never sees most queries' content |

Query linking for knowledge-graph retrieval usually goes beyond named entities to types and places; the region
and period of an information need are part of what a structured index is meant to capture. A and B both run, so
the effect of periods is reported separately.

## Decision

A, with B run beside it as an ablation. Every earlier run is kept and reported.

- `src/graph_retrieval/region_period.py`: the six grid regions and their Wikidata items; surface forms from the
  items' labels and aliases in English, Hindi and Kannada, plus "...Indian", and Kannada case endings joined to
  the word. Two Kannada forms Wikidata lacks (ಪಶ್ಚಿಮ ಭಾರತ, ಮಧ್ಯ ಭಾರತ) are added by rule. "East India Company"
  is not the region. Member lists are taken as Wikidata states them; the raw response is saved in
  `data/raw/regions_v1/`.
- Periods: year ranges (a range's first year counts from the next year: 600-1200 CE is the 7th to 12th
  century), "before/pre <year>" (every earlier century node in the graph) and named centuries.
- Weights: entity, region and period seeds form up to three groups of equal total weight. India (Q668) is never
  a seed, so a query that links only to India gets no seed, as a query with no entity already did.
- `query_seeds --regions [--periods]` writes `dev_v1_r_seeds.tsv` and `dev_v1_rp_seeds.tsv`; the runs are
  `ppr_r_*`, `ppr_rp_*` (hub power 1 and 0) and the fused `rrf_rp_dev_v1`, `rrf_rp_hub0_dev_v1`
  (`scripts/run_dev_runs.sh`).

## Results (dev, interim)

`results/benchmark/dev_v1/summary.md` (every run against BM25), `results/benchmark/dev_seeding_ppr_v1/summary.md`
(the new PPR runs against the old) and `results/benchmark/dev_seeding_rrf_v1/summary.md` (the new fused runs
against the old). The rules were designed after looking at dev queries; that is what dev is for, and it is
disclosed. Test queries were not read.

## Open

- Whether the reranker's candidates and the graph features (decisions 0036, 0037) move from `rrf_dev_v1` to a
  fused run with the new seeds: the author's call before the reranker runs.
- The primary graph system for RQ1 in the analysis plan.
