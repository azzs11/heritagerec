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
