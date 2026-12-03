# 0042: A type layer (instance of) beside the core graph

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026); an added layer, reported apart from the core
layer that carries the headline RQ1 result (specification Section 4).

## Why

After region and period seeding (decision 0039), graph retrieval on dev still reached the right region and period
but not the query's subject: the core graph has no "instance of" (P31) edges, so nothing says a document is about a
coin, a sculpture or a dance.

## What

`src/graph/type_layer.py` -> `data/graph/type_v1/`: entity -> class (truthy P31 from the raw responses the core
graph was built from, same revisions), class -> superclass (one step of P279), museum object -> class (Cleveland
`type`, the Met `objectName`, matched to the Wikidata class whose English label is the term, singular or plural;
aliases are not used because they reached wrong senses, e.g. "relief" -> terrain, "AX" -> Åland; unmatched terms
are listed in `results/graph/type_v1.json`). Query side (`region_period.load_types`, `find_types`): class labels
in English, Hindi and Kannada, only classes with at least 5 direct members. `query_seeds --types` -> `_rpt` seeds;
`ppr --layers type`.

Wikidata's class hierarchy is prior work (Vrandečić and Krötzsch, "Wikidata: a free collaborative knowledgebase",
CACM 2014); faceted retrieval over typed collections is long-standing practice. Using a type layer as a facet seed
for graph retrieval of heritage queries is this study's experiment.

## Result on dev (interim)

`results/benchmark/dev_typelayer_v1/summary.md`: no significant gain for PPR, and the fused run is slightly lower.
Reported as a negative result; not tuned further on dev. Limitations: few Hindi or Kannada class labels on
Wikidata, and no class with enough members for "dance" or "theatre".
