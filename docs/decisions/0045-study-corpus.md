# 0045: Corpus v1 is the study corpus

Date: 4 December 2026. Status: accepted by the author (4 Dec 2026).

## Why

The roadmap (specification Section 10) planned further corpus work after the first build: one-hop Wikipedia
neighbours, full museum runs, cleaning, more edge layers, and a freeze in week 9 (mid-January 2027). The analysis
plan was frozen on 2 December and the test split was run on 2-4 December, on corpus v1 as built on 19-20 November
(`data/corpus_v1/manifest.json`: snapshot checksum, per-source counts, raw-file checksums).

If the corpus changed now, the test results would describe a corpus no one can download, and re-running the test
queries on a new corpus would use the sealed test set a second time.

## Options

| Option | For | Against |
| --- | --- | --- |
| A. Corpus v1 is the study corpus; later corpus work is v2, reported as exploratory | Test results stay valid and reproducible; the test set is used once | The study's corpus is smaller than the roadmap's week-9 corpus |
| B. Finish the roadmap's corpus, freeze in January, re-run the test split | Larger, cleaner corpus | The test set is seen twice; the frozen plan's "run once" rule is broken |
| C. Finish the corpus, re-run only on dev, keep the v1 test results | Some later checks on the larger corpus | Results on two corpora in one paper, hard to read |

## Decision

Option A. Corpus v1, as recorded in `data/corpus_v1/manifest.json`, is the corpus of every result in the paper.
The graph (core layer v1), gazetteer, passages (`data/passages/manifest_v1.json`) and indexes are those built from
it. Any later corpus build is named v2; results on it are post hoc exploratory and are never compared with the
test results as if they were confirmatory.

## Consequences

- The roadmap's weeks 3-9 (corpus growth and freeze) no longer gate the evaluation; they become v2 work.
- The release (Zenodo, Hugging Face) publishes corpus v1 with its manifest, the test runs, judgements and qrels.
- Recorded as a deviation in `docs/plan/analysis_plan.md` Section 8.
