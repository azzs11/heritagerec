"""The relevance judge through a hosted API (decision 0022, addendum of 1 Dec 2026).

The same open-weight judge as `notebooks/relevance_judge.ipynb` (Gemma 4 31B, instruction-tuned), the same fixed
prompt (`judge_prompt.py`) and the same output records, served by one pinned provider through OpenRouter instead of
a Kaggle GPU, whose queue held the work for days. Fallbacks to other providers are off, so every label comes from
the same serving setup; the provider OpenRouter reports is saved with each judgement and must match the pin.

Greedy as far as an API allows: temperature 0, thinking off, at most MAX_TOKENS tokens. Pilot pairs go first, so
the agreement with the author's labels can be checked before the rest is paid for (`--pilot-only`). Results are
appended as they arrive and a rerun skips judged pairs, so a stopped run continues where it ended. Spending stops
at `--max-usd`.

Usage:
    uv run python -m src.benchmark.judge_api --split dev --pilot-only
    uv run python -m src.benchmark.judge_api --split dev
Needs OPENROUTER_API_KEY in .env. Output: results/judging/<split>_judgements_v1.jsonl (read by `judging agreement`
and `judging qrels`).
"""

import argparse
import csv
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime

import requests

from src.benchmark.judge_prompt import PROMPT_VERSION, judge_prompt, parse, template_sha256
from src.benchmark.judging import DATA, RESULTS, commit
from src.corpus.wikimedia import ROOT

URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemma-4-31b-it"  # Apache-2.0; the notebook's google/gemma-4-31B-it
# Chosen from OpenRouter's endpoint list on 1 Dec 2026: fp8 weights, the lowest fp8 price, full recent uptime.
PROVIDER = "parasail"
QUANTIZATION = "fp8"
MAX_TOKENS = 512  # the step-wise answer runs to about 250 tokens; 160 cut most answers before the score line
WORKERS = 8
RETRIES = 6


def request_body(prompt: str) -> dict:
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "reasoning": {"enabled": False},
        "provider": {"order": [PROVIDER], "quantizations": [QUANTIZATION], "allow_fallbacks": False},
        "usage": {"include": True},
    }


def call(session: requests.Session, key: str, prompt: str) -> dict:
    """One judgement; retries rate limits, server errors and dropped connections with a growing wait, fails on
    anything else."""
    for attempt in range(RETRIES):
        try:
            r = session.post(URL, headers={"Authorization": f"Bearer {key}"}, json=request_body(prompt), timeout=120)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == RETRIES - 1:
                raise
            time.sleep(2**attempt)
            continue
        if r.status_code == 200:
            body = r.json()
            if "choices" in body:
                return body
        if r.status_code not in (200, 408, 429, 500, 502, 503, 504) or attempt == RETRIES - 1:
            raise SystemExit(f"OpenRouter answered {r.status_code}: {r.text[:300]}")
        time.sleep(2**attempt)
    raise AssertionError("unreachable")


def record(pair: dict, body: dict, pilot: bool) -> dict:
    raw = (body["choices"][0]["message"].get("content") or "").strip()
    label, rationale = parse(raw)
    usage = body.get("usage", {})
    return {
        "pair_id": pair["pair_id"],
        "qid": pair["qid"],
        "doc_id": pair["doc_id"],
        "label": label,
        "rationale": rationale,
        "raw": raw,
        "pilot": pilot,
        "input_tokens": usage.get("prompt_tokens"),
        "output_tokens": usage.get("completion_tokens"),
        "cost_usd": usage.get("cost"),
        "model": MODEL,
        "served_model": body.get("model"),
        "provider": body.get("provider"),
        "quantization": QUANTIZATION,
        "api": "openrouter",
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": template_sha256(),
        "generation": {"temperature": 0, "max_tokens": MAX_TOKENS, "reasoning": "off"},
        "environment": {"repo_commit": commit()},
        "date": datetime.now(UTC).isoformat(),
    }


def run(split: str, pilot_only: bool, max_usd: float, key: str, call_fn=call, pairs_set: str = "pool") -> None:
    # "deep" is the diagnostic file below the pool (`judging deep`); its labels go to their own output, never the
    # qrels, and a pair the main run already judged is not paid for twice.
    source = {"pool": f"{split}_pool_v1.jsonl", "deep": f"{split}_deep_v1.jsonl"}[pairs_set]
    pairs = [json.loads(line) for line in (DATA / source).open(encoding="utf-8")]
    pilot_path = DATA / f"{split}_pilot_sheet_v1.csv"
    # Only the pair ids are read from the pilot sheet; the judge never sees the author's labels.
    pilot_ids = (
        {r["pair_id"] for r in csv.DictReader(pilot_path.open(encoding="utf-8-sig"))} if pilot_path.exists() else set()
    )
    main_out = RESULTS / f"{split}_judgements_v1.jsonl"
    out = main_out if pairs_set == "pool" else RESULTS / f"{split}_deep_judgements_v1.jsonl"
    RESULTS.mkdir(parents=True, exist_ok=True)
    done = set()
    for path in {main_out, out}:
        if path.exists():
            done |= {json.loads(line)["pair_id"] for line in path.open(encoding="utf-8")}
    # Pilot pairs first, then by the best rank any run gave the pair, so a run stopped by --max-usd leaves the top
    # ranks of every query judged rather than a random part of the pool.
    todo = sorted(
        (p for p in pairs if p["pair_id"] not in done),
        key=lambda p: (p["pair_id"] not in pilot_ids, p.get("best_rank") or 99, p["pair_id"]),
    )
    if pilot_only:
        todo = [p for p in todo if p["pair_id"] in pilot_ids]
    print(f"{len(pairs)} pairs; {len(pilot_ids)} pilot; {len(done)} already judged; {len(todo)} to do")

    lock = threading.Lock()
    spent, judged, no_score = 0.0, 0, 0
    stop = threading.Event()
    session = requests.Session()

    def one(p):
        if stop.is_set():
            return None
        return p, call_fn(session, key, judge_prompt(p["query"], p["title"], p["text"]))

    with ThreadPoolExecutor(WORKERS) as pool, out.open("a", encoding="utf-8") as f:
        for fut in as_completed([pool.submit(one, p) for p in todo]):
            result = fut.result()
            if result is None:
                continue
            p, body = result
            rec = record(p, body, p["pair_id"] in pilot_ids)
            if rec["provider"] and rec["provider"].lower() != PROVIDER:
                stop.set()
                raise SystemExit(f"served by {rec['provider']}, not the pinned {PROVIDER}: stopped")
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                judged += 1
                no_score += rec["label"] is None
                spent += rec["cost_usd"] or 0.0
                if judged <= 10 or judged % 100 == 0:
                    print(f"{judged} {p['qid']} label {rec['label']} | {rec['rationale'][:120]} (${spent:.3f} so far)")
                if spent >= max_usd and not stop.is_set():
                    stop.set()
                    print(f"stopped at ${spent:.2f} (--max-usd {max_usd}); run again to continue")
    print(f"judged {judged} pairs this run for ${spent:.3f}; {no_score} without a score line (rerun them later)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="dev")
    parser.add_argument("--pilot-only", action="store_true", help="judge only the author's pilot pairs")
    parser.add_argument("--pairs", choices=["pool", "deep"], default="pool", help="deep: the diagnostic file")
    parser.add_argument("--max-usd", type=float, default=2.0, help="stop once this much has been spent in this run")
    args = parser.parse_args()
    if args.split == "test":
        from src.benchmark.evaluate import plan_committed

        if not plan_committed():
            raise SystemExit("test pairs are judged only after docs/plan/analysis_plan.md is committed")
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise SystemExit("put OPENROUTER_API_KEY in .env (see .env.example)")
    run(args.split, args.pilot_only, args.max_usd, key, pairs_set=args.pairs)


if __name__ == "__main__":
    main()
