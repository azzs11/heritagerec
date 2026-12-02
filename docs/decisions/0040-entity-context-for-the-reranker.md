# 0040: Entity context for the cross-encoder (adapted from HIKE)

Date: 2 December 2026. Status: accepted by the author (2 Dec 2026, "use all if required"), dev only.

## Prior work this adapts

HIKE (Zhang, Zhang, Ao, Gao, Zhuang, Wei and He, "Mind the Gap: Cross-Lingual Information Retrieval with
Hierarchical Knowledge Enhancement", arXiv 2112.13510, 2021) links a query to Wikidata entities and gives a trained
cross-lingual ranker the entities' labels and descriptions in the document's language; it reports about +1.6
NDCG@10 over strong multilingual BERT rankers on CLIRMatrix. The idea that Wikidata's language-independent entities
bridge query and document languages is theirs.

## What this study does differently

No model is trained (HIKE trains on 10,000 queries per language pair; this benchmark has 48 dev queries). The
linker's entities, without India and without region or period seeds, are named in English, Hindi and Kannada from
our gazetteer and appended to the query the zero-shot cross-encoder (bge-reranker-v2-m3, decision 0008) reads:
`rerank score --entity-context data/queries/dev_v1_seeds.tsv`, run `bge_reranker_rp_ctx_dev_v1`. It is compared
with the same reranker on the same candidates without the context (`bge_reranker_rp_dev_v1`).

## Why

The dev known-item check found English queries whose only relevant article is in Kannada (t002, t003): BM25 and
every dense model miss it in their top 100, PPR ranks it first. The entity's Kannada name lets a text model see the
match too (RQ3).

## Result on dev (2 December 2026, interim)

`results/benchmark/dev_ctx_v1/summary.md`: no gain overall, and none on the 21 dev queries that have a relevant
document in another language than the query (the plain cross-encoder already does well there). Reported as a
negative result (secondary hypothesis S5 stays pre-registered for the test split); not tuned further on dev.
