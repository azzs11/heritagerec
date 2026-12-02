# 0022: Which LLM judges relevance

- Status: accepted (author, 2026-11-22)
- Date: 2026-11-21

## Context

The benchmark rules (specification Section 9) fix how relevance is judged: one LLM judge with a fixed
UMBRELA-style prompt, a 0–3 scale (3 directly about the query, 2 clearly related, 1 loosely related, 0 not
relevant), temperature 0, seeing only the query, title and text. The judge must not be a model used inside any
compared system, and must come from a different model family from the query generator (decision 0021). A free
open-weight multilingual model is tried first; a paid API is used only if weighted kappa with the author's labels
is below about 0.4, and then both runs are reported.

The judge reads queries and documents in English, Hindi and Kannada. A rough count of the work: the 30 Nov
interim needs the dev pools (40 queries, five baselines, top 10 each), and the full benchmark later needs the test
pools of every system plus re-pooling. Both counts are measured when the pools exist, not estimated here.

What the literature reports, so expectations are set before any run:

- UMBRELA (Upadhyay et al., 2024) reproduces Bing's LLM assessor with an open prompt; agreement with TREC
  assessors is fair at the label level, and system rankings correlate well.
- "Does UMBRELA work on other LLMs?" (Farzi et al., SIGIR-ICTIR 2025) ran UMBRELA on other LLMs: system-ranking correlations stay stable across
  models, per-label agreement varies more.
- A CIKM 2025 case study found open-weight 70B judges (Llama-3.1-70B, Qwen-2.5-72B) weak as a replacement
  for manual judging, with median per-topic kappa about 0.37 and 0.27.
- A 2026 study of backbone versions found no consistent gain from newer versions of the same family.

So a kappa near or below 0.4 is a real possibility, and the paid-API fallback in the rules may be needed.

## Options considered

All candidates below have Apache-2.0 licences (to be confirmed on each model card before use). Models with
NonCommercial licences (for example Cohere's Aya Expanse, CC BY-NC) are left out under the licence rule.

| Option | Size | Languages | Free hardware | For | Against |
| --- | --- | --- | --- | --- | --- |
| A. Gemma 4 31B (Google, April 2026) | 31B dense | Broad multilingual | Kaggle (2 × T4) in 4-bit; too large for one Colab T4 | Strongest dense candidate that runs free | Slow; Kaggle's weekly GPU quota |
| B. Gemma 4 26B-A4B | 26B mixture of experts, about 4B active | Broad multilingual | Kaggle; tight on one Colab T4 | Fast for its size | Unclear on Colab memory |
| C. Qwen3-14B (Alibaba) | 14B dense | About 119 languages | One Colab T4 in 4-bit | Easiest to run; well-tested as a judge family | Qwen judges were weakest in the CIKM 2025 study (an older version) |
| D. Sarvam-30B (Sarvam AI, 2026) | 30B | Built for Indian languages | Kaggle, to check | Likely best Hindi and Kannada reading | Newer, little evidence as a relevance judge |
| E. Paid API model | — | Strong | — | Highest agreement in most studies | Costs money; allowed only as the fallback in the rules |

## Proposed method of choice

1. **Shortlist two or three** of A–D, leaving out the generator's family.
2. **Pilot on dev only.** About 100 (query, document) pairs drawn from the dev pools once the baselines have
   run, stratified by language and by baseline rank. The author labels them on the same 0–3 scale, blind to
   systems and to any LLM label. The test set stays sealed, and these pilot labels are separate from the
   15-query validation on test.
3. **Each shortlisted model labels the same pairs** with the fixed prompt, saving model name, revision, prompt,
   date, and every label with its rationale.
4. **Choose by weighted kappa** (scikit-learn `cohen_kappa_score`, linear weights) with the author's labels,
   overall and per language, and report raw agreement too. Below about 0.4 for every candidate, the paid-API
   fallback runs as the rules say.

## Decision

Option A, **Gemma 4 31B** (`google/gemma-4-31B-it`), the free choice. The author asked for whatever runs free; this
is the strongest candidate that does.

- Model card checked 22 Nov 2026: Apache-2.0, not gated, revision `842da3794eaa0b77d5f08bae87a17459d91ff475`
  (31.3B parameters). The judging notebook records the revision it actually loads.
- It is outside the generator's families (Qwen3, Sarvam-M on Mistral; decision 0021) and is not used inside any
  compared system.
- It runs on Kaggle (2 x T4) in 4-bit. Google also publishes quantization-aware 4-bit weights of this model; the
  notebook uses them if they fit and load correctly, and records which weights it used.
- With one candidate, the pilot is a check, not a choice: about 100 dev pairs labelled blind by the author, weighted
  kappa (linear) overall and per language. Below about 0.4, the paid-API fallback runs as the rules say and both
  runs are reported.

## Implementation (23 Nov 2026)

- Prompt: `src/benchmark/judge_prompt.py`, adapted from UMBRELA's zero-shot prompt (castorini/umbrela,
  `qrel_zeroshot_bing.yaml`, commit `01cc3ab`, Apache-2.0). Two changes the benchmark rules require: the
  specification's 0-3 wording (3 directly about, 2 clearly related, 1 loosely related, 0 not relevant), and a
  one-sentence rationale before the `##final score:` line. The judge reads the query, the title and the first 800
  words of the text (`TEXT_WORDS`, waiting for the author's confirmation).
- Notebook: `notebooks/relevance_judge.ipynb` (Kaggle 2 x T4), the model loaded as its card shows
  (`AutoProcessor`, `AutoModelForMultimodalLM`), 4-bit, greedy decoding for temperature 0, thinking off. Pilot pairs
  are judged first. A T4 has no bfloat16, so the model computes in float16; the first outputs are checked before the
  full run.
- Steps: `src.benchmark.judging pool` (union of each run's top 10), `pilot` (100 pairs: 50 English, 25 Hindi,
  25 Kannada, half from ranks 1-3), `agreement` (weighted kappa, linear, overall and per language), `qrels`.


## Implementation note: batched judging (29 Nov 2026)

- The notebook judges `BATCH` = 8 pairs at once, left-padded, with the same model, revision, prompt, 4-bit loading
  and greedy decoding, as the query generation notebook does (decision 0021). Pilot pairs still come first; inside
  each group pairs are ordered by prompt length so a batch needs little padding. A batch that runs out of GPU memory
  is split in half and retried. Each output records its `batch_size`.
- Why: one pair at a time made the judge the slowest step before the interim checkpoint. Batching changes speed,
  not the judge; padded batches in float16 can differ from single-pair runs in rare near-ties, which is why the
  batch size is saved with every label.
- A run stops cleanly after `STOP_AFTER_HOURS` = 11 (Kaggle's limit is 12) and continues in a new version from the
  attached earlier output, skipping pairs already judged.
- Judging in rounds needs no change: `judging pool` keeps stable pair ids, so pooling later runs (dense, reranker)
  adds only new pairs, and the notebook judges only those.

## Where the judge runs (addendum, 1 Dec 2026)

Kaggle's T4 x2 queue held GPU work for days, so the author chose to run the judge through a hosted API before
any label existed, which keeps every label from one setup:

- Same open-weight model (Gemma 4 31B, instruction-tuned), same fixed prompt and prompt version, same record
  format; `src/benchmark/judge_api.py` calls it through OpenRouter, pinned to one provider (Parasail, fp8
  weights) with fallbacks to other providers off. Each judgement saves the provider OpenRouter reports, and a
  run stops if it differs from the pin. Chosen from OpenRouter's endpoint list on 1 Dec 2026: fp8 rather than
  the notebook's 4-bit, the lowest fp8 price, full recent uptime.
- Temperature 0 and thinking off; a hosted server does not promise bit-for-bit repeatable output, so the saved
  judgements, not a rerun, are the labels. The served weights' Hugging Face revision is not exposed by the API;
  the provider and date are recorded instead.
- Paid (prepaid OpenRouter credit, within the author's budget); this is the same open-weight judge, not the
  closed-model fallback of the benchmark rules, which still applies only if weighted kappa with the author's
  labels is below about 0.4. Pilot pairs are judged first and the agreement is checked before the rest.
- The notebook stays as the free way to rerun the judge on a GPU.
- The first pilot attempt through the API kept the notebook's limit of 160 new tokens; the judge writes its steps
  before the score line, so most answers were cut off before it. That attempt is kept, unused, in
  `results/judging/discarded/`; the limit is now 512 in both the API script and the notebook.
- With 512, every pilot answer had a score line, and the agreement with the author's labels
  (`results/judging/dev_pilot_agreement_v1.md`) is far below the 0.4 threshold of the benchmark rules. The full
  pool was not judged. The fallback of the rules applies: the next judge is chosen and checked on the same pilot
  pairs before any further pair is judged, and both runs are reported.

## The author's second pilot pass (addendum, 2 Dec 2026)

Before choosing another judge, the failed pilot was checked. The labels sit on the right pairs (the sheet's pair
ids, queries and titles match the pool, and the restored labels match the author's downloaded copy row for row),
and each row's text matches its title. The judge's label counts are close to the author's, yet agreement is at
chance, and the judge's one-sentence reasons hold up on the pairs where the two differ most. Several of the
first-pass labels do not fit the pair they sit on, for example the Kannada query "ಯಕ್ಷಗಾನ" against the
*Yakshagana* article (0), or "Rulers, dynasties and patrons of East India 1200-1550 CE" against *Mehrauli
Archaeological Park* (3). No shift of the label column fits better. The likeliest cause is that the labels were
entered against another row order in the spreadsheet; this cannot be proved from the file.

The author chose a blind second pass over the same 100 pairs before any other judge is paid for:

- `judging relabel` writes `data/judging/dev_pilot_sheet_v2.csv`: the same pairs, taken fresh from the pool, in
  a new random order (seed 20261202), with no labels. The first pass stays as it is and is never edited.
- `judging agreement --sheet v2` reports the judge against the second pass and the author's first pass against
  the second; both passes and both reports are kept and disclosed.
- Every sheet is now checked on read: each row must still show its pair's query and title, so a sheet sorted
  in only some columns is refused instead of scored.
- If the second pass agrees with the judge at about 0.4 or above, Gemma 4 31B stays the judge and the full pool
  is judged. If it does not, the paid fallback of the benchmark rules is chosen by an options comparison and run
  on the same pilot pairs, as above.
- Result (`results/judging/dev_pilot_agreement_v2.md`): the judge agrees with the second pass above the 0.4
  threshold, and the author's two passes agree poorly with each other, which supports the misplaced-label
  reading of the first pass. Gemma 4 31B stays the judge; the full dev pool is judged with it. Both pilot
  reports stay in the repository and both are disclosed.
- The spreadsheet export turned one pair id (`793398608e41`, *Jaoli State*) into `7.93E+49` in both passes. In
  the second pass it was put back by matching the row's query and title to the pool, where exactly one pair
  fits; the label was not touched. The row check now refuses any id that is not in the pool.

## Pooling and ties (addendum, 2 Dec 2026)

trec_eval, and so ir-measures, orders a run by score and breaks ties by document id, highest first; it ignores
the rank column. The pool had used the rank column, and the evaluator's own count of unjudged documents broke ties
by id lowest first, so documents tied at the cut could sit in a scored top 10 without a judgement while the count
said otherwise. Both now follow trec_eval's order (checked against pytrec_eval): the pool takes each run's top 10
by rank and adds any document in trec_eval's own top 10; already judged pairs are never dropped. One attempt pooled
every document tied with the tenth instead; PPR ties dozens of documents at the cut, so it was dropped after 877
of its pairs had been judged. Those judgements stay in `results/judging/dev_judgements_v1.jsonl` but are outside
the pool and the qrels.
