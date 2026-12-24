import json
from pathlib import Path
from typing import Any

import pytest

from evals.record import cost, main, record


def call(model: str, tokens_in: int, tokens_out: int) -> str:
    return json.dumps({"model": model, "input_tokens": tokens_in, "output_tokens": tokens_out})


@pytest.fixture
def logs(tmp_path: Path) -> Path:
    folder = tmp_path / "logs"
    folder.mkdir()
    haiku, sonnet = call("claude-haiku-5-5", 1000, 100), call("claude-sonnet-5-6", 2000, 50)
    (folder / "calls-naive.jsonl").write_text(f"{haiku}\n{haiku}\n", encoding="utf-8")
    (folder / "calls-judge.jsonl").write_text(f"{sonnet}\n", encoding="utf-8")
    (folder / "server-naive-1.log").write_text("not a call", encoding="utf-8")
    return folder


def run(output: Any = None, error: str | None = None) -> dict[str, Any]:
    parts = [
        {"pass": True, "reason": "ok", "assertion": {"type": "python"}},
        {"pass": False, "reason": "invents a step", "assertion": {"type": "llm-rubric"}},
    ]
    row = {
        "provider": {"label": "naive", "id": "http://127.0.0.1:8101/ask"},
        "metadata": {"case_id": "fee", "category": "not-in-faq"},
        "failureReason": 2 if error else 1,
        "error": error,
        "response": {"output": output} if output else None,
        "gradingResult": None if error else {"componentResults": parts},
    }
    return {"results": {"timestamp": "2026-12-24T20:11:56.948Z", "results": [row]}}


ANSWER = {"answer": "Check the settings.", "sources": [], "refused": True}


def test_cost_is_added_per_model(logs: Path) -> None:
    calls = cost(logs)
    assert calls["claude-haiku-5-5"] == {"calls": 2, "input": 2000, "output": 200, "usd": 0.0003}
    assert calls["claude-sonnet-5-6"] == {"calls": 1, "input": 2000, "output": 50, "usd": 0.0045}


def test_a_model_without_a_price_is_named(logs: Path) -> None:
    (logs / "calls-naive.jsonl").write_text(call("claude-new", 1, 1), encoding="utf-8")
    with pytest.raises(ValueError, match="claude-new"):
        cost(logs)


def test_record_keeps_the_answer_and_every_reason(logs: Path) -> None:
    entry = record(run(ANSWER), logs)
    assert (entry["date"], entry["usd"]) == ("2026-12-24", 0.0048)
    assert entry["answers"] == [
        {
            "prompt": "naive",
            "category": "not-in-faq",
            "case": "fee",
            "outcome": "failed",
            **ANSWER,
            "check": "ok",
            "judge": "invents a step",
        }
    ]


def test_an_error_is_recorded_as_an_error(logs: Path) -> None:
    answer = record(run(error="HTTP call failed\n    at file:///C:/Users/someone/x.js"), logs)
    assert answer["answers"][0]["outcome"] == "error"
    assert "Users" not in json.dumps(answer)


def test_a_scripted_run_is_not_recorded(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no model"):
        record(run(ANSWER), tmp_path)


def test_command_writes_the_file_once(logs: Path, tmp_path: Path) -> None:
    results, output = tmp_path / "r.json", tmp_path / "runs" / "r.json"
    results.write_text(json.dumps(run(ANSWER)), encoding="utf-8")
    assert main([str(results), str(logs), str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["usd"] == 0.0048
    assert main([str(results), str(logs), str(output)]) == 2
