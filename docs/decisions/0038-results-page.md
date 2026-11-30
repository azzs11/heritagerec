# 0038: A Results page that reads the interim report

- Status: accepted (author, 30 Nov 2026; design delegated)
- Date: 2026-11-30

## Context

Every page of the interface says "verdict: not measured", and nothing on the site answers the study's question as
results arrive. The interim report (`src/benchmark/interim.py`) already gathers, from the result files only, the
corpus, the graph, the benchmark, the judge's agreement with the author, the dev baselines and the coverage audit,
and says what each missing part waits for. The author also needs a one-page summary of results for applications.

## Options

| Option | For | Against |
| --- | --- | --- |
| A. A page that reads the interim report's JSON through one server route | One source for the site and the written report, so they cannot disagree; parts appear as their files arrive, with no further work; nothing typed in | The page follows the report's structure |
| B. A page that reads each result file through its own route | Each section independent | Six routes; the site and the report could drift apart |
| C. No page; link the written report | Nothing to build | The site keeps saying "not measured" after results exist |

## Decision

A. `GET /api/results` serves `results/interim/checkpoint_v1.json` exactly as written (503 with the command to run
when it is missing); `web/app/results/page.tsx` shows the dev baselines (primary measure with bootstrap intervals,
by group), the judge's agreement with the author, the coverage audit's key measures with Wilson intervals and the
second-pass agreement, and the benchmark with its sparse-tier quota and translation adequacy. Each missing part is a
slip naming the file it waits for and the step that writes it. Nothing from the test split appears, and the page is
labelled interim like the report.

The written report itself (`results/interim/checkpoint_v1.md`) is the one-page summary; it now shows the coverage
measures and the translation adequacy directly rather than pointing to their files.
