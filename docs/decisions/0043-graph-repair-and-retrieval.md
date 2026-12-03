# 0043: Repairing the knowledge graph by integrity constraints, and measuring the effect on retrieval

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026); design. Workstream W6 (specification
Section 10, Phase 1b). Secondary hypothesis S9 in the analysis plan.

## Why

Dev work found errors in the Wikidata-derived graph and gazetteer that changed retrieval: an alias that repeats a
broader entity's label ("ಭಾರತ", India, as an alias of Kochi, Kollam and Agra), a Kannada label belonging to
another entity (Konark Sun Temple), coordinates on another continent (data notes 10, 10b). Those were found by
reading dev queries, so their effect on dev is biased. This workstream finds errors without looking at any query,
repairs them by fixed rules or by the author within a fixed budget, and measures the retrieval effect.

## Design

- **Constraints** (each a small tested function over the core graph, the gazetteer and the raw responses):
  C1 a place with country India whose point is outside India's box (the explorer's box); C2 a name that is one
  entity's alias and another entity's main label in the same language; C3 two entities sharing a main label in the
  same language; C4 a person whose birth date follows their death date; C5 an India entity "located in" an entity
  whose country is not India.
- **Repairs**: unambiguous violations are repaired by a stated rule (for example C2: the alias stops linking);
  the rest are ranked by how many documents they touch, and the top 50 go to the author on a sheet (keep, repair,
  or drop, with a reason). Every repair is a row in a repairs file with its source; Wikidata is not edited during
  the study.
- **Measure**: raw vs repaired graph and gazetteer, everything else fixed: linking (seeds changed), PPR NDCG@10,
  fusion Recall@100, the cross-encoder's NDCG@10; dev now, test after the freeze.

Integrity constraints on graphs are long-standing database work (for example graph functional dependencies, Fan,
Wu and Xu, SIGMOD 2016); budgeted, human-in-the-loop repair is prior work cited in the paper. What this study adds
is the measured effect of such repairs on a downstream multilingual retrieval task.

## Addendum, 2 December 2026: the author's budget sheet

The author decided all 50 rows of `data/graph/repair_sheet_v1.csv` (2 Dec): 34 keep, 9 repair (C3: the name keeps
linking only to the entity in `keep_for`), 7 drop (C5: the "located in" edge is wrong, mostly chains through a
colonial polity or a self-loop). Rows the author marked "CHECK" were looked up in the saved Wikidata responses and
each decision held: the second "Jaipur" is a town in Assam; the second "Hampi" is the present-day town, not the
site; the three "Ranjit Vilas Palace" items lie in three different places (keep is right); the second
"पुरानी दिल्ली" is the recent administrative district; both "Bhojshala" items are the same complex in Dhar. Row
r048's reason was a copy of r047's and was corrected (different churches in Udupi district and Mangaluru); the
decision is unchanged.

Where the repairs apply: C3 repairs in the linker (`linker.sheet_label_drops`), C5 drops in the graph
(`ppr.dropped_edges`, used by PageRank and the graph features); `--raw-graph` keeps both out for the raw
comparison. On dev, no query's seeds change and the PageRank top 10s are the same (two queries reorder below rank
60), so the dev effect of the budgeted repairs is nil; the automatic C2 repairs are the ones that changed dev
seeds (2 queries). The sheet is frozen with the analysis plan; S9 is measured on test.
