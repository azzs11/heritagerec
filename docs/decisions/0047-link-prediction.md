# 0047: Link prediction on the core graph: a benchmark, a learned structural baseline, and a predicted layer

Date: 6 December 2026. Status: accepted by the author (6 Dec 2026: options A and C, all three phases). Post hoc
and exploratory: added after the test split was scored, outside the frozen analysis plan (Section 8 lists it).
This also settles RotatE, left "proposed" in decision 0008.

## Why

Three reasons, in order of weight.

1. Reviewers in information retrieval and knowledge graphs will ask why the graph lens is Personalized PageRank and
   not a learned graph model. Knowledge-graph embeddings (RotatE and its family) are the standard learned answer.
2. The test error analysis (`results/benchmark/error_analysis_test_v1.md`) found PageRank losing most where a
   relevant document is three or more steps from the seeds ("far"). Missing edges are one cause; link prediction
   is the standard way to propose them.
3. Decision 0031 measures how unevenly Wikidata describes Indian heritage. Whether knowledge-graph completion is
   also weaker for sparsely described entities says whether completion can close that gap or repeats it.

## Options

| Option | Prior work | For | Against |
| --- | --- | --- | --- |
| A. Neighbourhood heuristics: per-relation popularity, Adamic-Adar | Liben-Nowell and Kleinberg 2007 | No training; a floor that learned models must beat on a small graph | Adamic-Adar ignores the relation |
| B. Rule mining (AnyBURL) | Meilicke et al., IJCAI 2019 | Competitive with embeddings; each prediction has a readable rule | No software licence is stated on the distribution page (checked 6 Dec 2026); left out until one is |
| C. Embeddings: TransE, DistMult, ComplEx, RotatE (PyKEEN, MIT) | Bordes et al. 2013; Yang et al. 2015; Trouillon et al. 2016; Sun et al., ICLR 2019; Ali et al., JMLR 2021 (PyKEEN); Ruffinelli et al., ICLR 2020 (tuning matters) | The standard learned baseline; trains in minutes on a laptop | Overfits relations with few edges; less explainable |
| D. Path-based graph network (NBFNet) | Zhu et al., NeurIPS 2021 | Generalises path and PageRank-style scores | More setup; little gain expected at 24K nodes |
| E. Text-based completion (SimKGC, KG-BERT) | Wang et al., ACL 2022 | Strongest on sparse graphs | Reads text, against the rule that the graph holds only structure (0006) |

## Decision

Options A and C (B if AnyBURL's licence is confirmed later; D and E not built). Three phases.

**Phase A: a benchmark on the graph alone (no queries, no relevance labels).**
- Graph: the core layer with the author's repairs (decision 0043), as PageRank uses it.
- Evaluation triples: the typed Wikidata relations between entities (P131, P361, P149, ...). `about` and
  `in_period` edges are always training: they give context, and predicting them is linking, not completion.
- Split 80/10/10 by a fixed seed. Leakage rule: when a triple goes to validation or test, every training edge
  between the same two nodes, in either direction and under any relation, is removed, so an inverse
  ("has part" for "part of") or a near-duplicate ("location" for "located in") cannot give it away (Toutanova and
  Chen 2015 found this in FB15k). A held-out triple whose node would be left with no training edge goes back to
  training (transductive setting); the count is reported.
- Ranking: head and tail prediction against every node, filtered (other known true answers removed), with the
  realistic rank for ties (the mean of the optimistic and pessimistic rank; Berrendorf et al. 2020), computed the
  same way for every method. Metrics: MRR and Hits@1/3/10 from PyKEEN's metric classes.
- Training: negative sampling (32 per positive) with self-adversarial loss for every model (Sun et al. 2019);
  softplus loss collapsed DistMult on validation, and 1-vs-all training needs more memory than the laptop has.
- Tuning: a fixed grid per model (dimension 64 or 128, learning rate 0.001 or 0.01), chosen by validation MRR;
  then the chosen setting is trained with 5 seeds and test is reported as mean and spread.
- Breakdowns: per relation; per coverage tier of the anchor entity (the known side of the triple), with the
  provisional tiers of `src/queries/tiers.py`; entities outside the tier list are reported as "untiered".

**Phase B: the effect on retrieval (fitted on dev, applied to test once).**
- B1, a learned structural baseline: a document's score for a query is the model's score for "document about
  seed" (or "document in period seed"), averaged over the query's region-and-period seeds; the top 100 form a run,
  alone and in reciprocal rank fusion with BM25 and BGE-M3, against PageRank in the same places.
- B2, completion as a layer: the model trained on the whole graph proposes new typed edges; those above a
  threshold go into a separate layer, `predicted` (`data/graph/predicted_v1/`), never into core. PageRank and the
  fusion run with and without it; the threshold is chosen on dev. A layer of N edges is shared across relations in proportion to
  their edges in the graph, best first within each (a softmax over few possible tails gives higher probabilities, so
  one ranking would fill the layer with small relations). Results reported overall, on the "far" group and
  on the sparse tier.
- Phase B is run only if Phase A shows a model above the heuristic floor; otherwise the report says so and B1
  uses the best heuristic.
- New runs surface unjudged documents: they are pooled and judged by the same judge and prompt, and the number of
  unjudged documents in each top 10 is reported. The new judgements go to their own files (`<split>_kge_judgements_v1.jsonl`,
  `data/qrels/<split>_kge_v1.qrels`); the frozen pool, judgements and qrels are left byte for byte as they were.

**Phase C: the author's check.** The top 50 predicted links for sparse-tier entities go on a keep/drop sheet,
checked against sources. Precision@50 with a Wilson interval is reported; links that hold go to the gap list
released with the benchmark (decision 0031). Wikidata is not edited during the study.

## Consequences

- PyKEEN becomes a dependency. Everything runs on the laptop's CPU.
- The graph still holds only structured facts: predicted edges are a labelled layer, like the LLM triples of 0006.
- Results are post hoc and exploratory, never a test of the frozen plan; H1-H6 are unchanged.

## Result (6 Dec 2026)

Phase A ([report](../../results/graph/link_prediction_v1.md)): RotatE ranks held-out Wikidata edges best, TransE next;
both sit only a little above the popularity baseline. DistMult is well below it, and ComplEx collapsed to near-random
on three of five seeds (reported as is, not re-tuned).

Phase B: the dev rule chose the 2,000-edge predicted layer (`results/graph/predicted_rule_v1.json` gives the dev scores).
Applied once to test ([summary](../../results/benchmark/test_kge_v1/summary.md)), neither use helps. Ranking documents
by the embedding model scores below PageRank on the Wikidata graph (nDCG@10, significant after Holm), and the predicted
layer leaves PageRank and fusion unchanged within noise. Every new top-10 document was judged with the frozen judge and
prompt into separate files (`*_kge_*`); the frozen pools and qrels are untouched.

Reading: on this graph, completing missing edges with embeddings does not reach documents the observed edges miss.
Phase C (the author's keep/drop of 50 predicted links for sparse entities, `data/graph/predicted_sheet_v1.csv`) is
still open.

## Addendum (6 Dec 2026, night): ComplEx diagnosis, protocol v2, AnyBURL

**Diagnosis.** ComplEx stayed at random level on three of five v1 seeds. `link_prediction diagnose` retrained it
(64 dimensions, lr 0.01, as chosen in v1) on validation edges only, logging loss, embedding norm and non-finite values
every epoch and validation MRR every five (`results/graph/link_prediction_v1/diagnose_complex.json`). With the v1
loss (`nssa`, margin 9, built for distance models) the loss stalls on a plateau from the first epochs; seeds leave
it late or not at all, and v1's early stopping (three checks of five epochs) ended runs on the plateau and kept the
epoch-5 weights. With softplus every seed learns from the start. No value went non-finite. A five-epoch check then
showed the main cause under 1-vs-all training: PyKEEN starts ComplEx embeddings at standard deviation 1, which
saturates the softmax over 24,008 nodes (validation MRR 0.001); at 1e-3, as in Lacroix et al.'s reference code, the
same run reaches 0.174. The v1 collapse was a training fault, not a property of ComplEx on this graph. (v1 was
regularised: PyKEEN's ComplEx and DistMult carry a default L2 term.) v1 numbers stay reported, labelled.

**Protocol v2** (fixed before any v2 result; a first v2 start was stopped at epoch 5 of its first setting, when the
initialisation was found, and is not reported):
- DistMult and ComplEx: 1-vs-all cross-entropy (LCWA), reciprocal relations, N3 regularisation (Lacroix et al. 2018),
  initial standard deviation 1e-3, batch 256.
- TransE and RotatE: negative sampling with self-adversarial loss as published (Sun et al. 2019), unchanged.
- All four: the same 8 settings drawn once with seed 47 from dimension {128, 256, 512}, lr {0.0005, 0.001, 0.003,
  0.01} and N3 {0, 1e-4, 1e-3, 1e-2} (bilinear only); at most 200 epochs; early stopping after five checks of five
  epochs without gain; chosen on validation MRR; five seeds; test scored once. Runs are named `<model>_v2`.

**AnyBURL** (BSD-3-clause, University of Mannheim; jar AnyBURL-23-1x, SHA-256 d1977ee0…06b5; Java 21), now that its
licence is known: `src/graph/rule_prediction.py`, same split, same realistic filtered ranking (candidates it does not
list tie at the bottom). Learning time chosen on validation from {10, 50, 100} s; five learning runs stand in for
seeds; test scored once. The chosen rules are kept (`results/graph/link_prediction_v1/anyburl_rules.tsv`) as the
readable reason for each prediction.

**Phase B and C.** If a v2 model or AnyBURL is clearly better than v1 on validation, Phase B is repeated with it:
dev first, then test once, with the same rules as before; the Phase C sheet is rebuilt from its predictions.

## Result (7 Dec 2026): protocol v2, AnyBURL, path repair

Numbers are in the files linked; none are typed here.

**Phase A** ([report](../../results/graph/link_prediction_v1.md)). AnyBURL ranks held-out edges best of every method,
ahead of all embeddings and the popularity baseline. Under protocol v2 ComplEx trains on every seed and reaches
RotatE's v1 level; RotatE v2 is the best embedding. Two v2 runs were not completed and are not reported: DistMult
(stopped by hand: five epochs took about four hours and 5 GB of memory under 1-vs-all training) and TransE (dropped
by the author to save time). A validation-only probe of the ComplEx v2 grid found that with the 1e-3 initialisation
only the lr 0.01 settings leave the near-zero start: at lr 0.0005 the model stays at random for 60 epochs without
early stopping, a larger initialisation (std 0.1) learns, and N3 at 1e-2 holds it at zero at lr 0.003. Most of the
v2 grid therefore never trained; the chosen setting is still the validation best.

**Phase B with the better predictors.** Each was chosen on dev and scored on test once, judged into the separate
`*_kge_*` files; the frozen pools and qrels are untouched.
- RotatE v2 as a retrieval run and inside fusion
  ([test](../../results/benchmark/test_kge2_v1/summary.md), [fusion](../../results/benchmark/test_kge2_reach_v1/summary.md)):
  below PageRank and below fusion without it, as in v1.
- AnyBURL edge layer at the dev-chosen confidence ([choice](../../results/graph/predicted_rules_choice_v1.json),
  [test](../../results/benchmark/test_rules_v1/summary.md)): no change within noise.

**Why completion does not help: reach.** `src/graph/path_repair.py reach` counts relevant dev documents a layer newly
brings within two steps of their query's seeds ([report](../../results/graph/path_repair_v1.json)). Query seeds are
mostly places, while predicted edges are mostly about sites, so the predicted layers reach few new relevant documents.

**Path repair (post hoc).** The core graph keeps a statement target only when two corpus entities share it (0020),
so entities located in their own village lost their only "located in" (P131) edge. `path_repair layer` restores one
edge per such entity to the first graph node on its Wikidata P131 chain (`data/graph/repaired_p131_v1/`; chains
fetched live on 7 Dec, raw responses in `data/raw/path_repair_v1/`). These are Wikidata facts, not predictions. It
reaches more new relevant documents than any predicted layer with far fewer edges, yet PageRank on dev did not gain
([dev](../../results/benchmark/dev_pathrepair_v1/summary.md)): the newly reachable documents stay below the top 100,
because the repairs attach sites to high-degree district and state nodes. With hub down-weighting (degree^-h,
h in {0.5, 1, 2}, each against no layer at the same h) the layer gains on dev at every h
([0.5](../../results/benchmark/dev_repair_hub05_v1/summary.md), [1](../../results/benchmark/dev_repair_hub1_v1/summary.md),
[2](../../results/benchmark/dev_repair_hub2_v1/summary.md)), none significant. The rule fixed before that run sent a
pair to test only if it beat both no layer at its h and the frozen PageRank; all three passed, and the tie-break
(highest dev nDCG@10, stated after the dev run because the rule lacked one) chose h = 2
([choice](../../results/graph/repaired_hub_choice_v1.json)). On test it gains in the same direction, not
significantly ([test](../../results/benchmark/test_repair_hub2_v1/summary.md)).

**Reading.** On this graph, completing missing facts helps retrieval only when they lie on the paths queries walk,
and then only if hubs on those paths do not dilute them; none of the variants beats the frozen PageRank or BM25 on
test. Scores across summaries are not comparable: each new judging round adds relevant documents to the `*_kge_*`
qrels.

**Phase C sheet, rebuilt from AnyBURL.** `rule_prediction sheet` writes `data/graph/predicted_sheet_v2.csv`: the 50
most confident edges of the loosest rule layer whose entity is in the sparse coverage tier, each with the rule that
predicted it (AnyBURL's explanation output), how often that rule is right where it fires on the graph, and the rule in
words. The author marks each keep or drop against Wikidata and other sources. The v1 sheet (RotatE v1 predictions)
is kept unfilled for the record.
