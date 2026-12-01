"""Tests for the API judge (src/benchmark/judge_api.py): pilot first, resume, provider pin, records."""

import csv
import json

import pytest

from src.benchmark import judge_api


def answer(text, provider="Parasail"):
    return {
        "choices": [{"message": {"content": text}}],
        "model": judge_api.MODEL,
        "provider": provider,
        "usage": {"prompt_tokens": 900, "completion_tokens": 30, "cost": 0.0002},
    }


@pytest.fixture
def pool(tmp_path, monkeypatch):
    data, results = tmp_path / "data", tmp_path / "results"
    data.mkdir()
    monkeypatch.setattr(judge_api, "DATA", data)
    monkeypatch.setattr(judge_api, "RESULTS", results)
    monkeypatch.setattr(judge_api, "commit", lambda: "abc123")
    pairs = [
        {"pair_id": f"p{i}", "qid": "q001", "doc_id": f"d{i}", "query": "Hoysala temples", "title": "T", "text": "x"}
        for i in range(5)
    ]
    (data / "dev_pool_v1.jsonl").write_text("".join(json.dumps(p) + "\n" for p in pairs))
    with open(data / "dev_pilot_sheet_v1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["pair_id", "label"])
        w.writeheader()
        w.writerows([{"pair_id": "p3", "label": "2"}, {"pair_id": "p4", "label": "0"}])
    return results / "dev_judgements_v1.jsonl"


def test_pilot_only_then_resume_judges_each_pair_once(pool):
    calls = []

    def fake(session, key, prompt):
        calls.append(prompt)
        return answer("About Hoysala temples.\n##final score: 2")

    judge_api.run("dev", True, 5.0, "k", call_fn=fake)
    first = [json.loads(line) for line in pool.open()]
    assert sorted(r["pair_id"] for r in first) == ["p3", "p4"] and all(r["pilot"] for r in first)
    assert (
        "Parasail" == first[0]["provider"]
        and first[0]["label"] == 2
        and first[0]["rationale"] == "About Hoysala temples."
    )
    judge_api.run("dev", False, 5.0, "k", call_fn=fake)
    rows = [json.loads(line) for line in pool.open()]
    assert sorted(r["pair_id"] for r in rows) == ["p0", "p1", "p2", "p3", "p4"] and len(calls) == 5


def test_another_provider_stops_the_run(pool):
    with pytest.raises(SystemExit, match="not the pinned"):
        judge_api.run("dev", False, 5.0, "k", call_fn=lambda s, k, p: answer("x\n##final score: 1", "SomeoneElse"))


def test_request_pins_one_provider_without_fallbacks():
    body = judge_api.request_body("prompt")
    assert body["temperature"] == 0 and body["reasoning"] == {"enabled": False}
    assert body["provider"] == {"order": ["parasail"], "quantizations": ["fp8"], "allow_fallbacks": False}
