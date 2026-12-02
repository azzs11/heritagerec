"""The translate-then-search control (decision 0019): Hindi and Kannada queries translated to English.

Steps:
    input      data/queries/translation_input_v1.tsv: every Hindi and Kannada query of the benchmark (dev and test
               alike, made at the same time; test runs still wait for the frozen analysis plan).
    check      After notebooks/query_translation.ipynb: every input query has exactly one translation. Writes the
               author's adequacy sheet (meaning kept, entity names right: yes or no), a separate file, so the
               machine output is never edited.
    runs       data/queries/translate_<split>_v1.tsv for the runners: query id, "en", English text (`--split`; test
               only once the analysis plan is committed).
               BM25 then searches the English index, the dense models the whole corpus; the runs are named
               `<system>_translate_dev_v1` so pooling picks them up with the other dev runs.
    adequacy   The share of translations the author marked adequate, per language, with Wilson 95% intervals.

Usage:
    uv run python -m src.queries.translate input | check | runs | adequacy
Files:
    data/queries/translation_input_v1.tsv
    data/queries/translations_v1.tsv              from the notebook: query id, language, original, English
    data/queries/translations_v1.json             model, revision, toolkit version, settings, date
    data/queries/translation_adequacy_v1.csv      for the author
    data/queries/translate_dev_v1.tsv
    results/queries/translation_adequacy_v1.json
"""

import argparse
import csv
import json
from collections import Counter
from datetime import UTC, datetime

from statsmodels.stats.proportion import proportion_confint

from src.corpus.wikimedia import ROOT

QUERIES = ROOT / "data/queries/queries_v1.jsonl"
INPUT = ROOT / "data/queries/translation_input_v1.tsv"
TRANSLATIONS = ROOT / "data/queries/translations_v1.tsv"
ADEQUACY = ROOT / "data/queries/translation_adequacy_v1.csv"
RUN_INPUT = ROOT / "data/queries/translate_dev_v1.tsv"
REPORT = ROOT / "results/queries/translation_adequacy_v1.json"
SOURCE = ("hi", "kn")


def read_tsv(path) -> list[list[str]]:
    return list(csv.reader(open(path, encoding="utf-8"), delimiter="\t"))


def write_tsv(path, rows) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)


def queries() -> list[dict]:
    return [json.loads(line) for line in QUERIES.open(encoding="utf-8")]


def make_input() -> None:
    rows = [[q["qid"], q["language"], " ".join(q["text"].split())] for q in queries() if q["language"] in SOURCE]
    write_tsv(INPUT, rows)
    print(f"{INPUT.relative_to(ROOT)}: {len(rows)} queries ({dict(Counter(r[1] for r in rows))})")


def check() -> None:
    wanted = {r[0]: r for r in read_tsv(INPUT)}
    got = Counter(r[0] for r in read_tsv(TRANSLATIONS))
    problems = [f"{q}: {got[q]} translations" for q in wanted if got[q] != 1]
    problems += [f"{q}: not an input query" for q in got if q not in wanted]
    empty = [r[0] for r in read_tsv(TRANSLATIONS) if not r[3].strip()]
    problems += [f"{q}: empty translation" for q in empty]
    if problems:
        raise SystemExit("\n".join(problems))
    # The author's marks are kept; queries added later (the sparse-tier top-up, 0031) get blank rows to mark. A kept
    # row whose machine translation changed is flagged rather than silently re-marked.
    marked = list(csv.DictReader(ADEQUACY.open(encoding="utf-8-sig"))) if ADEQUACY.exists() else []
    old = {r["qid"]: r for r in marked}
    rows, added, changed = [], 0, []
    for qid, lang, original, english in read_tsv(TRANSLATIONS):
        if qid in old:
            rows.append(old[qid])
            if old[qid]["english"] != english:
                changed.append(qid)
            continue
        rows.append(
            {"qid": qid, "language": lang, "original": original, "english": english, "adequate": "", "notes": ""}
        )
        added += 1
    if changed:
        raise SystemExit(f"translations differ from the marked ones for {', '.join(changed)}: check before re-marking")
    with open(ADEQUACY, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["qid", "language", "original", "english", "adequate", "notes"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"translations complete: {len(wanted)}; {ADEQUACY.relative_to(ROOT)}: {added} rows added for the author")


def runs(split: str = "dev") -> None:
    if split == "test":
        from src.benchmark.evaluate import plan_committed

        if not plan_committed():
            raise SystemExit("test runs wait for the committed analysis plan")
    wanted = {q["qid"] for q in queries() if q["split"] == split}
    rows = [[qid, "en", " ".join(english.split())] for qid, _, _, english in read_tsv(TRANSLATIONS) if qid in wanted]
    out = RUN_INPUT.with_name(f"translate_{split}_v1.tsv")
    write_tsv(out, rows)
    print(f"{out.relative_to(ROOT)}: {len(rows)} {split} queries")


def adequacy() -> None:
    rows = list(csv.DictReader(ADEQUACY.open(encoding="utf-8-sig")))
    bad = [r["qid"] for r in rows if r["adequate"].strip().lower() not in ("yes", "no")]
    if bad:
        raise SystemExit(f"adequate must be yes or no: {', '.join(bad)}")
    report = {"generated": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "by_language": {}}
    for lang in SOURCE:
        group = [r for r in rows if r["language"] == lang]
        k = sum(r["adequate"].strip().lower() == "yes" for r in group)
        lo, hi = proportion_confint(k, len(group), alpha=0.05, method="wilson") if group else (None, None)
        report["by_language"][lang] = {
            "adequate": k,
            "of": len(group),
            "share": round(k / len(group), 3) if group else None,
            "ci95": [round(float(lo), 3), round(float(hi), 3)] if group else None,
        }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["by_language"]))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["input", "check", "runs", "adequacy"])
    p.add_argument("--split", default="dev", choices=["dev", "test"], help="runs: which split's queries")
    a = p.parse_args()
    if a.step == "runs":
        runs(a.split)
    else:
        {"input": make_input, "check": check, "adequacy": adequacy}[a.step]()


if __name__ == "__main__":
    main()
