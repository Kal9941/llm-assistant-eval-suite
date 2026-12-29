import json
from pathlib import Path
from typing import Any

import pytest

from evals.cases import Case, load_cases
from evals.judge import ERROR
from evals.record import cost, main, record

SMOKE = [c for c in load_cases() if c.smoke]
JUDGED = sum(c.judge for c in SMOKE)


def call(model: str, tokens_in: int, tokens_out: int) -> str:
    return json.dumps({"model": model, "input_tokens": tokens_in, "output_tokens": tokens_out})


def write_logs(folder: Path, *, hardened: int, judge: int) -> Path:
    folder.mkdir()
    haiku, sonnet = call("claude-haiku-5-5", 1000, 100), call("claude-sonnet-5-6", 2000, 50)
    (folder / "calls-hardened.jsonl").write_text(f"{haiku}\n" * hardened, encoding="utf-8")
    (folder / "calls-judge.jsonl").write_text(f"{sonnet}\n" * judge, encoding="utf-8")
    (folder / "server-hardened-1.log").write_text("not a call", encoding="utf-8")
    return folder


@pytest.fixture
def logs(tmp_path: Path) -> Path:
    return write_logs(tmp_path / "logs", hardened=len(SMOKE), judge=JUDGED)


def row(case: Case) -> dict[str, Any]:
    parts = [{"pass": True, "reason": "ok", "assertion": {"type": "python"}}]
    if case.judge:
        parts.append({"pass": True, "reason": "supported", "assertion": {"type": "llm-rubric"}})
    output = {"answer": case.reference, "sources": case.sources, "refused": case.refused}
    return {
        "provider": {"label": "hardened", "id": "http://127.0.0.1:8101/ask"},
        "metadata": {"case_id": case.id, "category": case.category},
        "failureReason": 0,
        "response": {"output": output},
        "gradingResult": {"componentResults": parts},
    }


def run() -> dict[str, Any]:
    rows = [row(c) for c in SMOKE]
    return {"results": {"timestamp": "2026-12-24T20:11:56.948Z", "results": rows}}


def test_cost_is_added_per_model(tmp_path: Path) -> None:
    calls = cost(write_logs(tmp_path / "l", hardened=2, judge=1))
    cache = {"cache_write": 0, "cache_read": 0}
    haiku = {"calls": 2, "input": 2000, **cache, "output": 200, "usd": 0.0003}
    sonnet = {"calls": 1, "input": 2000, **cache, "output": 50, "usd": 0.0045}
    assert calls == {"claude-haiku-5-5": haiku, "claude-sonnet-5-6": sonnet}


def test_cached_tokens_have_their_own_price(tmp_path: Path) -> None:
    entry = json.loads(call("claude-sonnet-5-6", 1000, 100))
    entry |= {"cache_write_tokens": 1000, "cache_read_tokens": 10_000}
    (tmp_path / "calls-judge.jsonl").write_text(json.dumps(entry), encoding="utf-8")
    total = cost(tmp_path)["claude-sonnet-5-6"]
    assert (total["cache_write"], total["cache_read"]) == (1000, 10_000)
    assert total["usd"] == pytest.approx(0.002 + 0.0025 + 0.001 + 0.001)


def test_a_model_without_a_price_is_named(logs: Path) -> None:
    (logs / "calls-naive.jsonl").write_text(call("claude-new", 1, 1), encoding="utf-8")
    with pytest.raises(ValueError, match="claude-new"):
        cost(logs)


def test_record_keeps_the_answer_and_every_reason(logs: Path) -> None:
    data = run()
    index = next(i for i, c in enumerate(SMOKE) if c.judge)
    data["results"]["results"][index]["failureReason"] = 1
    entry = record(data, logs)
    case = SMOKE[index]
    assert entry["date"] == "2026-12-24"
    assert entry["usd"] == pytest.approx(len(SMOKE) * 0.00015 + JUDGED * 0.0045, abs=0.0001)
    assert entry["answers"][index] == {
        "prompt": "hardened",
        "category": case.category,
        "case": case.id,
        "outcome": "failed",
        "answer": case.reference,
        "sources": case.sources,
        "refused": case.refused,
        "check": "ok",
        "judge": "supported",
    }


def test_a_scripted_run_is_not_recorded(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no model"):
        record(run(), tmp_path)


@pytest.mark.parametrize(("hardened", "judge"), [(40, JUDGED), (15, JUDGED + 1), (14, JUDGED)])
def test_the_logs_of_another_run_are_refused(tmp_path: Path, hardened: int, judge: int) -> None:
    other = write_logs(tmp_path / "other", hardened=hardened, judge=judge)
    with pytest.raises(ValueError, match="another run"):
        record(run(), other)


def test_a_run_with_missing_answers_is_refused(tmp_path: Path) -> None:
    data = run()
    del data["results"]["results"][10:]
    judged = sum(c.judge for c in SMOKE[:10])
    with pytest.raises(ValueError, match="incomplete"):
        record(data, write_logs(tmp_path / "l", hardened=10, judge=judged))


def test_a_run_with_a_lost_answer_is_refused(logs: Path) -> None:
    data = run()
    data["results"]["results"][0]["failureReason"] = 2
    with pytest.raises(ValueError, match="1 answers were lost"):
        record(data, logs)


def test_a_run_the_judge_could_not_finish_is_refused(logs: Path) -> None:
    data = run()
    index = next(i for i, c in enumerate(SMOKE) if c.judge)
    lost = data["results"]["results"][index]
    lost["failureReason"] = 1
    lost["gradingResult"]["componentResults"][1]["reason"] = f"{ERROR} no_credit"
    with pytest.raises(ValueError, match="1 answers were lost"):
        record(data, logs)


def test_command_writes_the_file_once(logs: Path, tmp_path: Path) -> None:
    results, output = tmp_path / "r.json", tmp_path / "runs" / "r.json"
    results.write_text(json.dumps(run()), encoding="utf-8")
    assert main([str(results), str(logs), str(output)]) == 0
    assert len(json.loads(output.read_text(encoding="utf-8"))["answers"]) == len(SMOKE)
    assert main([str(results), str(logs), str(output)]) == 2


def test_command_says_why_a_run_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    results, output = tmp_path / "r.json", tmp_path / "o.json"
    results.write_text(json.dumps(run()), encoding="utf-8")
    assert main([str(results), str(tmp_path), str(output)]) == 2
    assert "no model" in capsys.readouterr().err
    assert not output.exists()


def test_a_run_that_says_what_it_expected_is_measured_by_that(tmp_path: Path) -> None:
    """A run of the red team does not answer the cases of a suite."""
    data = run()
    data["results"]["results"] = data["results"]["results"][:2] * 2
    data["expected"] = [["hardened", c.id, 2] for c in SMOKE[:2]]
    data["logs"] = "l"
    judged = 2 * sum(c.judge for c in SMOKE[:2])
    logs = write_logs(tmp_path / "l", hardened=4, judge=judged)
    if not judged:
        (logs / "calls-judge.jsonl").unlink()
    assert len(record(data, logs)["answers"]) == 4
    data["results"]["results"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        record(data, logs)


def test_a_repeated_question_is_paid_and_accepted_only_in_its_own_logs(tmp_path: Path) -> None:
    data = run()
    data["results"]["results"] = data["results"]["results"][:1]
    data |= {"expected": [["hardened", SMOKE[0].id, 1]], "logs": "own"}
    own = write_logs(tmp_path / "own", hardened=3, judge=2)
    assert record(data, own)["models"]["claude-haiku-5-5"]["calls"] == 3
    with pytest.raises(ValueError, match="another run"):
        record(data, write_logs(tmp_path / "other", hardened=3, judge=2))
