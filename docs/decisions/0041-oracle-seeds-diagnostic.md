# 0041: Oracle seeds, a diagnostic for graph retrieval

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026); a diagnostic, never reported as a system.

Replacing an automatic component with gold input to bound its effect is a common analysis in IR; candidate
references for entity linking in queries (to be read and confirmed before citing): Hasibi, Balog and Bratsberg,
"Entity Linking in Queries: Tasks and Evaluation", ICTIR 2015. This applies the idea to graph retrieval for
heritage queries.

`src/graph_retrieval/oracle_seeds.py` seeds PageRank from what each dev query is known to be about: the author's
target entity (curation) and the region and period of the grid cell the query was generated from (decision 0021),
with the same seed rules as the linker's region and period seeds (decision 0039). Two oracles are run:
`oracle_entity_ppr_hub0_dev_v1` (target entity only) and `oracle_ppr[_hub0]_dev_v1` (entity plus cell facets).

Caveat found on dev: curation edited some queries away from their cell (q050 came from an East India 1800-1947
cell but asks about Khajuraho), so cell facets are a noisy oracle. A clean oracle needs the author to mark each dev
query's region, period and subject. Results: `results/benchmark/dev_oracle_v1/summary.md`.

## Addendum, 2 December 2026: the clean oracle from the author's facet marks (W4)

The author marked region, period, subject and entities for all 48 dev queries, blind to the systems
(`data/queries/dev_facets_v1.csv`; 19 queries name one or more entities). Entity names were matched to graph nodes
in `data/queries/dev_facets_entities_v1.csv`: most by exact label or alias; Chhau, Chandela dynasty and
Manibhadresvara Siva Temple by hand (confirmed by the author, 2 Dec); Eastern Ganga dynasty, Bengal Sultanate and Bengali
theatre have no node in the graph and give no seed. "none", "pan-India" (India is never a seed) and undated periods
give no seed.

`oracle_seeds --source facets` writes three seed sets so the loss can be split by part: all marks
(`oracle_facets`), entities only (`oracle_facets_ent`), region and period only (`oracle_facets_rp`), each run
through PageRank with hub power 0. The new top-10 documents were pooled and judged (47 pairs) before scoring.
`src/benchmark/linking_loss.py` splits the scored queries by whether the author marked an entity and reports, per
group, each run's NDCG@10 and Recall@100 and the oracle-minus-linker difference with a paired test
(`results/benchmark/dev_linking_v1/linking_loss.md`).

What dev shows (read from that file, not restated here): with perfect linking, graph retrieval moves little. On
queries with a marked entity, the oracle and the linker are close, and both sit near the dense text system on
NDCG@10. On queries described only by region, period and subject, graph retrieval stays far below text whatever the
seeds, and the author's facets do no better than the linker's. So on dev the shortfall is the graph's structure on
facet queries, not query linking; the linking part of the analysis plan's claim (H6 as worded in revision 2) is not
supported on dev and is revised in the draft (revision 3), for the author to approve.
