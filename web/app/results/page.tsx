"use client";

import { Load, MarginNote, MissingSlip, Seal, fmt } from "@/components/ui";
import { api, type Findings, type InterimReport, type Share } from "@/lib/api";
import { useResource } from "@/lib/useResource";

import s from "../pages.module.css";

/**
 * Results (decision 0038). First the test-split findings, read from the file src/benchmark/findings.py writes (the
 * README's results section comes from the same file); then the earlier interim report on the development questions,
 * read from the file src/benchmark/interim.py writes. Nothing is typed in, so the site and the written reports can
 * never disagree.
 */

const STRATA: Record<string, string> = {
  karnataka_state: "Karnataka, state list",
  karnataka_asi: "Karnataka, ASI",
  hindi_belt_state: "Hindi belt, state lists",
  hindi_belt_asi: "Hindi belt, ASI",
  rest_asi: "Rest of India, ASI",
  unesco_ich: "UNESCO intangible heritage",
};
// The same measures the written report shows (src/benchmark/interim.py, COVERAGE_SHOWN).
const COVERAGE = ["item on Wikidata", "English description", "Hindi label", "Kannada label", "English Wikipedia article"];
const LANGUAGE: Record<string, string> = { en: "English", hi: "Hindi", kn: "Kannada" };

const pct = (x: number) => `${Math.round(x * 100)}%`;

function ShareCell({ x }: { x?: Share }) {
  if (!x || x.share == null || !x.ci95) return <span className={s.faint}>n/a</span>;
  return (
    <>
      <b className="num">{pct(x.share)}</b>{" "}
      <span className={`num ${s.faint}`}>
        [{pct(x.ci95[0])}, {pct(x.ci95[1])}]
      </span>
    </>
  );
}

function Waits({ r, part, what, next }: { r: InterimReport; part: string; what: string; next: string }) {
  return <MissingSlip part={r.sources[part] ?? part} reason={`${what} waits for this file.`} fix={next} title="not measured yet" />;
}

function Baselines({ r }: { r: InterimReport }) {
  const b = r.baselines;
  if (!b) {
    return (
      <Waits
        r={r}
        part="baselines"
        what="Which lens wins on the 40 development queries"
        next="the judge's labels (notebooks/relevance_judge.ipynb), then judging qrels and src.benchmark.evaluate --split dev"
      />
    );
  }
  const primary = b.settings.primary;
  const systems = Object.entries(b.systems).sort(([, a], [, c]) => (c.measures[primary]?.mean ?? 0) - (a.measures[primary]?.mean ?? 0));
  const groups = b.groups ?? {};
  return (
    <>
      <p className={s.small}>
        <span className="num">{b.queries_scored}</span> development queries scored
        {b.queries_without_relevant_judgement.length ? (
          <>
            {" "}
            (<span className="num">{b.queries_without_relevant_judgement.length}</span> left out: no document judged
            relevant)
          </>
        ) : null}
        . {primary}, mean over queries with a 95% bootstrap interval; highest first.
      </p>
      <div className={s.scroll} role="region" aria-label="Systems on the development queries" tabIndex={0}>
        <table className={s.table}>
          <thead>
            <tr>
              <th scope="col">System</th>
              <th scope="col">{primary}</th>
              <th scope="col">Unjudged in top 10</th>
            </tr>
          </thead>
          <tbody>
            {systems.map(([name, x]) => {
              const m = x.measures[primary];
              return (
                <tr key={name}>
                  <td className="mono">{name.replace(/_dev_v1$/, "")}</td>
                  <td>
                    {m ? (
                      <>
                        <b className="num">{fmt(m.mean, 3)}</b>{" "}
                        <span className={`num ${s.faint}`}>
                          [{fmt(m.ci95[0], 3)}, {fmt(m.ci95[1], 3)}]
                        </span>
                      </>
                    ) : (
                      <span className={s.faint}>n/a</span>
                    )}
                  </td>
                  <td className="num">{x.unjudged_in_top10 ?? "n/a"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {Object.entries(groups).map(([field, values]) => (
        <div key={field}>
          <h3 className={s.h3}>By {field.replace(/_/g, " ")}</h3>
          <div className={s.scroll} role="region" aria-label={`${primary} by ${field}`} tabIndex={0}>
            <table className={s.table}>
              <thead>
                <tr>
                  <th scope="col">System</th>
                  {Object.entries(values).map(([v, g]) => (
                    <th scope="col" key={v}>
                      {LANGUAGE[v] ?? v} <span className={`num ${s.faint}`}>({g.queries})</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {systems.map(([name]) => (
                  <tr key={name}>
                    <td className="mono">{name.replace(/_dev_v1$/, "")}</td>
                    {Object.entries(values).map(([v, g]) => (
                      <td className="num" key={v}>
                        {g.systems[name] != null ? fmt(g.systems[name]!, 3) : "n/a"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </>
  );
}

function Judge({ r }: { r: InterimReport }) {
  const j = r.judge_pilot;
  if (!j) {
    return (
      <Waits
        r={r}
        part="judge_pilot"
        what="How far the judge agrees with the author"
        next="the judge's labels on the 100 pilot pairs, then uv run python -m src.benchmark.judging agreement --split dev"
      />
    );
  }
  const rows = [["all", j.overall] as const, ...Object.entries(j.by_language ?? {})];
  return (
    <table className={s.table}>
      <thead>
        <tr>
          <th scope="col">Query language</th>
          <th scope="col">Pairs</th>
          <th scope="col">Weighted kappa (linear)</th>
          <th scope="col">Raw agreement</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([lang, x]) => (
          <tr key={lang}>
            <td>{LANGUAGE[lang] ?? lang}</td>
            <td className="num">{x.n}</td>
            <td className="num">{x.weighted_kappa_linear == null ? "n/a" : fmt(x.weighted_kappa_linear, 2)}</td>
            <td className="num">{pct(x.raw_agreement)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Coverage({ r }: { r: InterimReport }) {
  const c = r.coverage_audit;
  if (!c) return <Waits r={r} part="coverage_audit" what="The coverage audit" next="uv run python -m src.coverage_audit.fill" />;
  const total = Object.values(c.progress).reduce((a, b) => a + b, 0);
  const rc = r.coverage_recheck;
  return (
    <>
      <p className={s.small}>
        <span className="num">{total}</span> entries from official monument lists, matched to Wikidata by hand. An item
        existing is not the same as an item saying anything: shares with Wilson 95% intervals.
      </p>
      <div className={s.scroll} role="region" aria-label="What Wikidata holds for official monument lists" tabIndex={0}>
        <table className={s.table}>
          <thead>
            <tr>
              <th scope="col">List</th>
              {COVERAGE.map((m) => (
                <th scope="col" key={m}>
                  {m}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(c.strata).map(([k, st]) => (
              <tr key={k}>
                <td>{STRATA[k] ?? k}</td>
                {COVERAGE.map((m) => (
                  <td key={m}>
                    <ShareCell x={st.measures[m]} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rc ? (
        <p className={s.small}>
          A blind second pass gave the same answer in <span className="num">{rc.agree}</span> of{" "}
          <span className="num">{rc.compared}</span> entries ({pct(rc.share)}, 95% [{pct(rc.ci95[0])}, {pct(rc.ci95[1])}
          ]); the disagreements were settled with a reason each.
        </p>
      ) : null}
    </>
  );
}

function Benchmark({ r }: { r: InterimReport }) {
  const q = r.queries;
  if (!q) return <Waits r={r} part="queries" what="The benchmark" next="uv run python -m src.queries.curation finalize" />;
  const t = r.translation_adequacy;
  return (
    <>
      <p className={s.small}>
        <span className="num">{q.queries}</span> questions, written by a model from descriptions of real searchers and
        curated by hand: <span className="num">{q.by_split.dev ?? 0}</span> for development,{" "}
        <span className="num">{q.by_split.test ?? 0}</span> sealed for the final test. A linkable entity in{" "}
        <span className="num">{pct(q.linkable_share_overall)}</span> of them.
        {r.pool ? (
          <>
            {" "}
            The development pool holds <span className="num">{fmt(r.pool.pairs)}</span> question–document pairs from{" "}
            <span className="num">{Object.keys(r.pool.runs).length}</span> runs, top <span className="num">{r.pool.depth}</span>{" "}
            each.
          </>
        ) : null}
      </p>
      <table className={s.table}>
        <thead>
          <tr>
            <th scope="col">Questions about thinly described places (decision 0031)</th>
            <th scope="col">Needed</th>
            <th scope="col">Have</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(q.sparse_quota).map(([split, x]) => (
            <tr key={split}>
              <td>{split}</td>
              <td className="num">{x.needed}</td>
              <td>
                <span className="num">{x.have}</span> {x.met ? null : <Seal kind="pending">top-up coming</Seal>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <h3 className={s.h3}>Translated questions</h3>
      {t ? (
        <table className={s.table}>
          <thead>
            <tr>
              <th scope="col">Language</th>
              <th scope="col">Translations marked adequate</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(t.by_language)
              .filter(([, x]) => x.of)
              .map(([lang, x]) => (
                <tr key={lang}>
                  <td>{LANGUAGE[lang] ?? lang}</td>
                  <td>
                    <span className="num">
                      {x.adequate} of {x.of}
                    </span>{" "}
                    <ShareCell x={{ share: x.share, ci95: x.ci95 }} />
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      ) : (
        <Waits
          r={r}
          part="translation_adequacy"
          what="How many machine translations keep the question's meaning"
          next="the author's marks in data/queries/translation_adequacy_v1.csv, then uv run python -m src.queries.translate adequacy"
        />
      )}
    </>
  );
}

const signed = (x: number) => `${x >= 0 ? "+" : "\u2212"}${Math.abs(x).toFixed(3)}`;
const pHolm = (p: number) => (p < 0.001 ? "< 0.001" : p.toFixed(3));

function TestFindings({ f }: { f: Findings }) {
  const top = [...f.systems].sort((a, b) => b.ndcg - a.ndcg).slice(0, 8);
  return (
    <>
      <p className={s.small}>
        <Seal kind="measured">test</Seal> The six primary tests of the frozen analysis plan, one Holm correction across
        them. Labels: one LLM judge ({f.judging.models.join(", ")}) over <span className="num">{fmt(f.judging.pairs)}</span>{" "}
        pooled pairs; a human validation of 15 questions is in progress.
      </p>
      <div className={s.scroll} role="region" aria-label="The six primary tests on the test questions" tabIndex={0}>
        <table className={s.table}>
          <thead>
            <tr>
              <th>#</th>
              <th>Hypothesis (as the plan states it)</th>
              <th>Measure</th>
              <th>Difference [95% CI]</th>
              <th>p (Holm)</th>
              <th>Verdict</th>
            </tr>
          </thead>
          <tbody>
            {f.primary.map((h) => (
              <tr key={h.hypothesis}>
                <td className="mono">{h.hypothesis}</td>
                <td>{h.statement}</td>
                <td className="mono">{h.measure}</td>
                <td className="num">
                  {signed(h.difference)}{" "}
                  <span className={s.faint}>
                    {h.ci95 ? `[${signed(h.ci95[0])}, ${signed(h.ci95[1])}]` : h.groups ? `groups ${h.groups[0]} / ${h.groups[1]}` : ""}
                  </span>
                </td>
                <td className="num">{pHolm(h.p_holm)}</td>
                <td>{h.verdict}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3 className={s.h2}>The strongest systems</h3>
      <div className={s.scroll} role="region" aria-label="The strongest systems on the test questions" tabIndex={0}>
        <table className={s.table}>
          <thead>
            <tr>
              <th>System</th>
              <th>Kind</th>
              <th>nDCG@10 [95% CI]</th>
              <th>Recall@100</th>
            </tr>
          </thead>
          <tbody>
            {top.map((r) => (
              <tr key={r.run}>
                <td>{r.name}</td>
                <td>{r.family}</td>
                <td className="num">
                  {r.ndcg.toFixed(3)}{" "}
                  <span className={s.faint}>
                    [{r.ndcg_ci[0].toFixed(3)}, {r.ndcg_ci[1].toFixed(3)}]
                  </span>
                </td>
                <td className="num">{r.recall.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3 className={s.h2}>Secondary hypotheses</h3>
      <dl className={s.small}>
        {f.secondary.map((x) => (
          <div key={x.key}>
            <dt>
              <span className="mono">{x.key}</span> {x.statement}
            </dt>
            <dd className={s.faint}>{x.result}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

export default function Results() {
  const res = useResource(api.results, "results");
  const found = useResource(api.findings, "findings");
  return (
    <article className="page">
      <header className={s.head}>
        <h1 className={s.title}>Results</h1>
        <p className={s.lede}>
          Does graph structure beat text for Indian heritage retrieval? The answer on the held-out test questions,
          read from the same file as the written report, then the earlier interim checkpoint on the development
          questions.
        </p>
      </header>
      <Load res={found} what="the test findings">
        {(f) => (
          <section className="folio">
            <div>
              <h2 className={s.h2}>Does the graph beat the text?</h2>
              <TestFindings f={f} />
            </div>
            <MarginNote>
              Every figure is in <span className="mono">results/benchmark/findings_{f.split}_v1.json</span>, written by{" "}
              <span className="mono">src/benchmark/findings.py</span> from the evaluation files; the hypotheses and tests
              were frozen in <span className="mono">docs/plan/analysis_plan.md</span> before any test run.
            </MarginNote>
          </section>
        )}
      </Load>
      <Load res={res} what="the results">
        {(r) => (
          <section className="folio">
            <div>
              <h2 className={s.h2}>Earlier: the interim checkpoint</h2>
              <p className={s.small}>
                <Seal kind="pending">interim</Seal> {r.label.replace(/^INTERIM\s*/, "")}
              </p>
              <h2 className={s.h2}>Development questions</h2>
              <Baselines r={r} />
              <h2 className={s.h2}>Can the judge be trusted?</h2>
              <Judge r={r} />
              <h2 className={s.h2}>The graph&apos;s blind spot</h2>
              <Coverage r={r} />
              <h2 className={s.h2}>The benchmark</h2>
              <Benchmark r={r} />
            </div>
            <MarginNote>
              Built <span className="num">{r.generated.slice(0, 10)}</span> at commit{" "}
              <span className="mono">{r.commit.slice(0, 7)}</span> by <span className="mono">src/benchmark/interim.py</span>.
              Every figure is in <span className="mono">results/interim/checkpoint_v1.json</span>, and each section
              names its source in the Ledger. It was built before the test questions were opened.
            </MarginNote>
          </section>
        )}
      </Load>
    </article>
  );
}
