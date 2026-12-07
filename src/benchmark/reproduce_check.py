"""Check that regenerated results match the committed ones, number for number (REPRODUCE.md, fast path).

`snapshot` saves every number in the committed result files and the README's results block; after the results are
regenerated, `compare` reads them again and fails, listing the differences, if any number differs. Dates, commit
hashes and build times are left out of the comparison: they change on every run by design. `runs <evaluation>`
prints the run files a committed evaluation used, so a rerun scores exactly those runs (a glob would also pick up
runs added later).

Usage:
    uv run python -m src.benchmark.reproduce_check snapshot
    uv run python -m src.benchmark.reproduce_check runs test_v1
    uv run python -m src.benchmark.reproduce_check compare
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

from src.corpus.wikimedia import ROOT

TARGETS = [
    "results/benchmark/test_v1/summary.json",
    "results/benchmark/test_translate_v1/summary.json",
    "results/benchmark/primary_test_v1.json",
    "results/benchmark/findings_test_v1.json",
]
README = ROOT / "README.md"
SNAPSHOT = ROOT / ".reproduce_snapshot.json"
IGNORE = {"generated", "built", "date", "commit", "time", "elapsed_seconds"}
TOLERANCE = 1e-9


def flatten(value, path: str = "") -> dict[str, object]:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k not in IGNORE:
                out.update(flatten(v, f"{path}/{k}"))
        return out
    if isinstance(value, list):
        out = {}
        for i, v in enumerate(value):
            out.update(flatten(v, f"{path}[{i}]"))
        return out
    return {path: value}


def readme_block(text: str) -> str:
    m = re.search(r"<!-- results:start -->(.*?)<!-- results:end -->", text, re.S)
    return m.group(1).strip() if m else ""


def read_all(root: Path = ROOT) -> dict:
    out = {t: flatten(json.loads((root / t).read_text(encoding="utf-8"))) for t in TARGETS}
    out["README.md#results"] = {"/text": readme_block((root / "README.md").read_text(encoding="utf-8"))}
    return out


def same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        try:
            return math.isclose(float(a), float(b), rel_tol=0, abs_tol=TOLERANCE)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return False
    return a == b


def differences(before: dict, after: dict) -> list[str]:
    out = []
    for name in before:
        b, a = before[name], after.get(name, {})
        for key in sorted(set(b) | set(a)):
            if key not in a or key not in b or not same(b[key], a[key]):
                out.append(
                    f"{name}{key}: committed {str(b.get(key, '(missing)'))[:80]!r}, now {str(a.get(key, '(missing)'))[:80]!r}"
                )
    return out


def runs(evaluation: str) -> list[str]:
    summary = json.loads((ROOT / f"results/benchmark/{evaluation}/summary.json").read_text(encoding="utf-8"))
    return [s["file"] for s in summary["systems"].values()]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=("snapshot", "runs", "compare"))
    p.add_argument("evaluation", nargs="?")
    a = p.parse_args()
    if a.step == "snapshot":
        SNAPSHOT.write_text(json.dumps(read_all(), ensure_ascii=False))
        print(f"saved {sum(len(v) for v in read_all().values())} values from {len(TARGETS) + 1} files")
    elif a.step == "runs":
        print(" ".join(runs(a.evaluation)))
    else:
        diffs = differences(json.loads(SNAPSHOT.read_text()), read_all())
        if diffs:
            print(f"REPRODUCTION FAILED: {len(diffs)} values differ from the committed results", file=sys.stderr)
            print("\n".join(diffs[:30]), file=sys.stderr)
            sys.exit(1)
        print("reproduced: every number matches the committed results")


if __name__ == "__main__":
    main()
