# Analysis plan (frozen 2 December 2026)

- Status: **frozen, 2 December 2026** (revision 3 of `docs/plan/analysis_plan_draft.md`, approved by the author as
  a whole). Committed before any test-split run; any later change is a dated deviation in Section 8.
- Revision 1 (22 Nov, recommended answers approved 24 Nov) is in the git history. Revision 2 replaces it because the
  dev work of 1-2 December changed what can be tested: the benchmark grew to 238 queries (48 dev / 190 test), the
  judge was validated, and the dev diagnosis (decisions 0039-0042) produced hypotheses about reach and query
  linking. **The author's 24 Nov approval does not carry over: this revision needs approval as a whole.**
- Revision 3 (same day) changes Section 0 and H6 only: the clean oracle from the author's facet marks (decision 0041
  addendum, `results/benchmark/dev_linking_v1/linking_loss.md`) showed on dev that perfect linking moves graph
  retrieval little, so "fails mostly through linking" is replaced by a query-kind claim. Revision 2's H6 (region and
  period seeds beat entity seeds) moves to the secondary hypotheses as S12.
- Approved by the author as a whole on 2 December 2026 and frozen as `docs/plan/analysis_plan.md`. The items that
  needed the author's choice are settled in place (marked **[settled]**); the dev picks are in Section 3.
- Numbers quoted from dev are there to justify the design only; they are read from the files named and are not
  results.

## 0. The claim under test

One sentence, stated before the test run so the test can confirm or reject it:

> In multilingual heritage retrieval, knowledge-graph evidence is a **reach** signal rather than a **ranking**
> signal: it adds little precision where text already finds the document, but it reaches documents text does not,
> and those are concentrated among under-covered entities and documents in another script than the query. Graph
> retrieval works when a query names an entity and fails on queries described only by region, period and subject,
> and that failure is the graph's structure, not query linking.

Each part maps to a hypothesis below. Any part may fail; the paper reports what the test shows.

## 1. Hypotheses

### 1.1 Primary family (confirmatory; Holm across all six; alpha 0.05)

| # | RQ | Hypothesis | Comparison on the test split | Measure |
| --- | --- | --- | --- | --- |
| H1 | RQ1 (ranking) | Graph retrieval alone ranks differently from BM25 (two-sided; dev suggests lower) | `ppr_rp_hub0` vs BM25 | NDCG@10 |
| H2 | RQ1 (reach) | Adding graph retrieval to text fusion finds more relevant documents | RRF(BM25, BGE-M3, `ppr_rp_hub0`) vs RRF(BM25, BGE-M3) | Recall@100 |
| H3 | RQ1 (structure, not just entities) | The reach comes from the graph's structure, not only from knowing the entities | RRF(BM25, BGE-M3, `ppr_rp_hub0`) vs RRF(BM25, BGE-M3, `bm25_ent_a050`) | Recall@100 |
| H4 | RQ2 | The best combination ranks better than the best single text system | `bge_reranker_rp` vs `bge_m3_all` | NDCG@10 |
| H5 | RQ3 | On Hindi and Kannada queries, a graph-including system beats translate-then-search | on the Hindi and Kannada test queries: H4's system vs `bge_m3_all_translate` | NDCG@10 |
| H6 | Query kind | Graph retrieval's gap to text depends on the kind of query: it is smaller on queries with a target entity than on queries without one | per-query difference `ppr_rp_hub0` minus BM25, queries with a curation target entity vs queries without; two-sided permutation test on the difference of the two groups' means (as S1) | NDCG@10 |

Why these six: H1 keeps the specification's RQ1 question; H2 and H3 test reach and separate structure from entity
knowledge (the entity-expanded BM25 control of decision 0033); H4 is RQ2; H5 is RQ3; H6 is the query-kind claim.
H6 groups queries by the curation `target_entity` field, which every test query already carries, so no new marking
of the test split is needed and the groups are fixed before any run.
The family is kept to six so the corrected tests keep their power (Section 5).

**[settled]**: the six stay the primary family, H5 included; its low power is stated with its result (Section 5).
`src/benchmark/primary.py` runs the six tests as stated here and applies one Holm correction across them
(`results/benchmark/primary_<split>_v1.md`); it was built and tested on dev before freezing.

### 1.2 Secondary hypotheses (pre-registered; reported with intervals and p-values, outside the Holm family)

| # | Hypothesis | Test |
| --- | --- | --- |
| S1 | Reach concentrates where coverage is thin: H2's per-query Recall@100 gain is larger for sparse-tier than rich-tier queries | two-sided permutation test on the difference of tier means; OLS of the gain on the continuous coverage score (decision 0031) |
| S2 | Reach concentrates across scripts: among relevant documents in another language than the query, the share in the top 100 is higher with graph than without | paired test over queries that have such documents |
| S3 | With correct links, graph retrieval alone beats text on entity queries | on test queries with an author-marked target entity: PPR from that entity vs BM25 and vs BGE-M3 (oracle; a diagnostic, never presented as a system) |
| S4 | Graph features add little inside LambdaMART | NDCG@10 of LambdaMART with and without the graph feature group (decision 0037 ablation), interval of the difference; read as "no evidence of a gain" only if the interval excludes gains above 0.03 |
| S5 | Entity context helps the cross-encoder across scripts (decision 0040) | reranker with vs without entity context, on queries with a relevant document in another script |
| S6 | Coverage tiers (decision 0031, unchanged from revision 1): RQ1 and RQ3 per tier; tier interaction; regression on coverage | as in revision 1 Section 4a; pairs = H1's and H5's |
| S7 | The judge agrees with people on test as on the dev pilot | weighted, unweighted and binary kappa on the 15-query validation, overall, per language, per tier and per system (judge-bias check) |
| S9 | Repairing the knowledge graph by query-independent integrity constraints improves retrieval where the repairs apply (decision 0043) | on the test queries whose linked seeds differ between the raw and the repaired gazetteer (a set fixed by the repairs, before any run): PPR NDCG@10 repaired vs raw, paired test; the count of such queries and the effect over all queries are reported too. The repairs and the author's sheet decisions are frozen with this plan |
| S10 | Facts used as graph structure reach documents that the same facts written as text do not (decision 0044) | fusion with PPR vs fusion with the facet-prefixed dense run, Recall@100; and both together vs each |
| S11 | The graph's reach survives reranking where coverage is thin | the cross-encoder over graph-including candidates vs over text-only candidates (`bge_reranker_text`), NDCG@10, per coverage tier with the sparse-minus-rich interaction (as S1) |
| S12 | Region and period seeds help graph retrieval (revision 2's H6) | PPR with region and period seeds (decision 0039) vs PPR with the linker's entity seeds, same hub power, NDCG@10, paired test |
| S13 | Linking loss is small (decision 0041 addendum) | not testable on the test split without new marks; reported from dev only, labelled as a dev diagnostic |
| S8 | Corpus gaps, not systems, explain queries with no relevant document | share of test queries with no document judged 2+ to depth 10, and to depth 20 in a diagnostic deeper pool (never in the qrels) |

### 1.3 Exploratory (no claims, labelled exploratory in the paper)

- E1: Results by query type, language and style; the type layer (decision 0042); hub power and restart variants;
  Qwen3-Reranker if added; recommendation and explanation fidelity (RQ4).
- **H-X (generality)** **[settled]**: not chosen at freezing, so dropped from this plan. If a public-benchmark
  rerun is done later, it is reported as post hoc exploratory work.

## 2. Queries and split

- 238 queries: the 200 grid queries (50 per type; 40 in Hindi or Kannada) and 38 sparse-tier top-up queries
  (decision 0031). Split 48 dev / 190 test (`results/queries/split_v1.md`), sparse quota met. The test split stays
  sealed until this plan is frozen.
- Queries with no document judged 2 or higher are left out of NDCG@10 and Recall@100 and counted (decision 0021);
  S8 reports them.
- The 15 validation queries (phase 2) are drawn from the test split by `src/benchmark/validation.py`.

## 3. Systems and dev picks

Every run named here exists on dev (`results/retrieval/runs/*_dev_v1.trec`). The pick rule: highest dev NDCG@10
(Recall@100 for H2 and H3's graph run), ties to the simpler system. Picks are written into this table, by run
name, when the author approves; the dev numbers behind them are in `results/benchmark/dev_v1/summary.md`.

| Role | Candidates on dev | Pick |
| --- | --- | --- |
| Best PPR (H1, H2, H3) | `ppr_*` core-layer runs (hub power 1, 0.5, 0; entity, region, region and period seeds) | `ppr_rp_hub0` (best on NDCG@10 and Recall@100) |
| Entity-expanded BM25 (H3) | `bm25_ent_a025`, `a050`, `a100` | `bm25_ent_a050` |
| Best single text system (H4) | BM25, BM25+RM3, BGE-M3, multilingual-e5, MiniLM | `bge_m3_all` (near tie with BM25+RM3) |
| Best combination (H4, H5) | `rrf_*`, `ltr_*`, `bge_reranker_*` and their stack | `bge_reranker_rp` (cross-encoder over the region and period fusion) |
| Best translate-then-search (H5) | `*_translate_dev_v1` | `bge_m3_all_translate` |

## 4. Measures

Computed by `src/benchmark/evaluate.py` with ir-measures (trec_eval's code); none hand-written.

- NDCG@10 with grades 0-3 as gains (H1, H4, H5, H6). Recall@100 from grade 2 (H2, H3). Also P@5, MAP, reciprocal
  rank at 10, and the judged share of the top 10 with every table.
- The evaluation script tests either measure (`--test-measure`, e.g. `R(rel=2)@100` for H2 and H3); made and tested
  before freezing.
- Type coverage@10 as approved on 24 Nov (distinct document types in the top 10 over six), descriptive only.
- Re-pooling: the pool takes each run's top 10 by rank and by trec_eval's order (decision 0022 addendum), and every
  pair is judged before the test evaluation; unjudged documents in any top 10 are reported (expected zero).

## 5. Statistics and power

- 95% percentile bootstrap intervals over queries (10,000 resamples, seed 20261122); paired two-sided
  randomization tests (10,000 permutations, same seed); Holm across the primary family.
- Power (Sakai, "Topic set size design", Information Retrieval Journal 2016): with the per-query spread of the
  dev differences and about 140 scorable test queries (dev had about 75% scorable), the smallest difference
  detected with 80% power at the Holm-adjusted level for the first-ranked test is about 0.04-0.06 NDCG@10. H5 runs
  on the Hindi and Kannada test queries only (about 30 scorable) and can detect only large differences; this is
  stated in the paper whatever the outcome. `src/benchmark/power.py` computes these figures from dev
  (`results/benchmark/power_v1.md`); it flags H2 as the closest to its detectable difference, so H2's outcome is
  the least certain of the six.
- Subgroup results (type, language, style) are descriptive and not tested, so the paper does not hunt for
  significant subgroups.

## 6. What may and may not be tuned

- Tuning (BM25, RM3, PPR restart and hub power, fusion k, reranker depth, seeding rules, linker rules) uses dev
  only; untuned runs are reported beside tuned ones.
- LambdaMART: 5-fold cross-validation split by query on the test split, folds fixed by seed (decision 0037).
- Nothing changes after the first test-split run; any later change is a deviation (Section 8). Linker rules and
  seeding rules found on dev are frozen with this plan.

## 7. Judging

- One LLM judge: Gemma 4 31B, instruction-tuned, through OpenRouter pinned to one provider at fp8, temperature 0,
  thinking off, fixed prompt v1 adapted from UMBRELA (decision 0022 and addenda). The dev pilot: the author's first
  pass (kappa near zero; labels found misplaced) and blind second pass (weighted kappa 0.62) are both reported
  (`results/judging/dev_pilot_agreement_v1.md`, `_v2.md`).
- Test validation: the author and a second person judge the same 15 test queries blind (S7). **[settled]**: the
  second person is named before the validation sheet goes out; if none is available, S7 reports the author against
  the judge only and the paper says so. Either way the analysis does not change.
- Disclosure: queries LLM-generated and author-curated; labels LLM-judged; validation human-judged with kappa.

## 8. Deviations

Every change and every unplanned event after freezing, with its date and reason. None of them changed a
hypothesis, a system, a setting, a measure or a test.

| Date | What happened | Effect on the results |
| --- | --- | --- |
| 2-3 Dec 2026 | BGE-M3's test search stopped twice on the laptop's GPU, out of memory, after most queries. `src/retrieval/dense.py` now frees the GPU cache after each query and saves each query's ranking so a stopped search resumes (decision 0024 addendum, 3 Dec) | None intended: each query is rescored on its own with the same model, candidates and weights. The test run was produced by the resumable code |
| 3 Dec 2026 | Run order changed: every system except the three cross-encoder runs was run, pooled and judged first, then the cross-encoder runs | None: the same runs, pooled into one pool and judged by the same judge before any primary test |
| 3 Dec 2026 | An interim evaluation of the systems run so far (no cross-encoder or LambdaMART) was computed and seen (`results/benchmark/test_interim_v1/`) before the full evaluation | None: nothing was changed after it; the full evaluation used the plan's scripts unchanged. Kept for the record |
| 3-4 Dec 2026 | Test judging stopped three times at OpenRouter spending limits (workspace monthly, workspace lifetime, key) and resumed after the author raised them | None: no pair was skipped; the final pool has no unjudged pair (`results/judging/test_pool_v1.json`); costs are in the judgement file |
| 4 Dec 2026 | Corpus v1 fixed as the study corpus; the roadmap's later corpus work becomes v2, exploratory (decision 0045) | Makes explicit the corpus the test results describe |
| 4 Dec 2026 | S9's paired test could not be run: the repairs change the linked seeds of only one test query, and a paired test needs at least two (`scripts/evaluate_test.sh` skips it) | The count and the effect over all queries are reported, as the plan asks (raw and repaired PageRank runs are both in `results/benchmark/test_v1/`). The repaired graph's dropped edges also reorder some other queries' PageRank rankings without changing their seeds; this is reported as post hoc exploratory, with the repairs' effect on the graph itself |
| 4 Dec 2026 | Post hoc analyses added after the test evaluation: H1-H6 at other relevance levels (`src/benchmark/sensitivity.py`), where the graph wins and loses (`src/benchmark/error_analysis.py`), graph repair as a quality result (`src/graph/repair_report.py`), and a router on seed specificity whose rule was fitted on dev and then applied to test once (decision 0046) | None on H1-H6: the confirmatory results are unchanged. Each added analysis is labelled exploratory in its own report |
| 6 Dec 2026 | Link prediction added after the test evaluation (decision 0047): a benchmark on the core graph alone (`src/graph/link_prediction.py`), knowledge-graph embeddings as a retrieval run and as a separate `predicted` edge layer, each setting chosen on validation triples or dev queries and applied to test once (`src/graph_retrieval/kge.py`); 7 Dec: rule-based prediction with AnyBURL (`src/graph/rule_prediction.py`), a second embedding protocol after a ComplEx training fault was found, and a `repaired_p131` layer restoring lost Wikidata "located in" edges, alone and with hub down-weighting (`src/graph/path_repair.py`), each chosen on dev by a rule stated before its run and applied to test once | None on H1-H6: the confirmatory results are unchanged. Every result is labelled exploratory in its own report |
| 6 Dec 2026 | Repair difficulty added after the test evaluation (decision 0048): features of the reviewed C3 and C5 violations against the author's decisions, and a budget simulation (`src/graph/repair_difficulty.py`) | None on H1-H6: graph quality only, no retrieval run; labelled exploratory in its report |
