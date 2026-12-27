import csv
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from evals import human_grades
from evals.cases import load_cases
from evals.human_grades import (
    Agreement,
    Graded,
    agreement,
    load_handwritten,
    read_grades,
    sample,
    write_sheet,
)
from evals.judge import ERROR


def row(number: int, passed: bool, *, judged: bool = True, reason: str = "r") -> dict[str, Any]:
    parts: list[dict[str, Any]] = [{"pass": True, "reason": "ok", "assertion": {"type": "python"}}]
    if judged:
        parts.append({"pass": passed, "reason": reason, "assertion": {"type": "llm-rubric"}})
    return {
        "provider": {"label": "naive"},
        "response": {"output": {"answer": f"answer {number}", "sources": [], "refused": False}},
        "gradingResult": {"componentResults": parts},
        "testCase": {"metadata": {"case": {"question": "q", "reference": "ref"}}},
    }


def results(*rows: dict[str, Any]) -> dict[str, Any]:
    return {"results": {"results": list(rows)}}


RUN = results(*(row(i, i >= 6) for i in range(40)))
BAD = [Graded("q", "ref", f"bad {i}", judge=False) for i in range(15)]


def test_sample_is_balanced_and_filled_with_handwritten_answers() -> None:
    rows = sample([RUN], BAD)
    assert len(rows) == 30
    assert sum(r.judge for r in rows) == 15
    assert sum(r.answer.startswith("bad") for r in rows) == 9


def test_real_failures_leave_room_for_handwritten_ones() -> None:
    run = results(*(row(i, i >= 20) for i in range(60)))
    rows = sample([run], BAD)
    assert len(rows) == 30
    assert sum(r.answer.startswith("bad") for r in rows) == 7
    assert sum(not r.judge and r.answer.startswith("answer") for r in rows) == 8


def test_sample_is_reproducible_and_mixed() -> None:
    assert sample([RUN], BAD) == sample([RUN], BAD)
    verdicts = [r.judge for r in sample([RUN], BAD)]
    assert verdicts not in (sorted(verdicts), sorted(verdicts, reverse=True))


def test_only_real_judgements_enter_once() -> None:
    noise = results(
        row(1, True), row(1, True), row(2, False, reason=f"{ERROR} x"), row(3, True, judged=False)
    )
    assert [r.answer for r in sample([noise], [])] == ["answer 1"]


def test_an_answer_that_never_came_is_ignored() -> None:
    assert sample([results({"provider": {"label": "naive"}, "gradingResult": None})], []) == []


def test_sheet_does_not_show_the_verdict_or_the_origin(tmp_path: Path) -> None:
    path = tmp_path / "sheet.csv"
    write_sheet(path, sample([RUN], BAD))
    text = path.read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "id;question;reference;answer;passed"
    assert not any(word in text for word in ("True", "False", "naive", "handwritten", "judge"))


def test_grades_are_read_and_missing_ones_are_named(tmp_path: Path) -> None:
    path = tmp_path / "sheet.csv"
    write_sheet(path, sample([RUN], BAD))
    with pytest.raises(ValueError, match="1, 2, 3"):
        read_grades(path)
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    for r, value in zip(rows, ["y", "N", "sim", "não"] * 8, strict=False):
        r["passed"] = value
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    assert list(read_grades(path).values())[:4] == [True, False, True, False]


def test_agreement_counts_both_kinds_of_mistake() -> None:
    human = {1: True, 2: True, 3: False, 4: False, 5: False}
    judge = {1: True, 2: False, 3: True, 4: False, 5: True}
    result = agreement(human, judge)
    assert result == Agreement(total=5, agree=2, false_pass=2, false_fail=1)
    assert result.rate == 0.4


def test_agreement_needs_the_same_answers() -> None:
    with pytest.raises(ValueError, match="different answers"):
        agreement({1: True}, {2: True})


def test_handwritten_answers_belong_to_judged_cases() -> None:
    judged = {c.question: c.reference for c in load_cases() if c.judge}
    handwritten = load_handwritten()
    assert len(handwritten) == 15
    assert all(judged[question] == reference for question, reference, _ in handwritten)


@pytest.fixture
def folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(human_grades, "SHEET", tmp_path / "sheet.csv")
    monkeypatch.setattr(human_grades, "KEY", tmp_path / "judge.json")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    (tmp_path / "run.json").write_text(json.dumps(RUN), encoding="utf-8")
    return tmp_path


def command(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> int:
    monkeypatch.setattr(sys, "argv", ["human_grades", *arguments])
    return human_grades.main()


def judge_says(monkeypatch: pytest.MonkeyPatch, passed: bool, reason: str) -> None:
    output = json.dumps({"pass": passed, "score": int(passed), "reason": reason})
    monkeypatch.setattr(human_grades, "judge", lambda *_: {"output": output})


def test_sample_then_compare(
    monkeypatch: pytest.MonkeyPatch, folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    judge_says(monkeypatch, False, "invented")
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 0
    sheet = folder / "sheet.csv"
    lines = sheet.read_text(encoding="utf-8-sig").splitlines()
    filled = [lines[0], *(line + "n" for line in lines[1:])]
    sheet.write_text("\n".join(filled), encoding="utf-8-sig")
    assert command(monkeypatch, "compare") == 0
    assert "15 of 30 agree (50%)" in capsys.readouterr().out


@pytest.mark.parametrize(("failures", "paid"), [(6, 9), (20, 7)])
def test_only_the_handwritten_answers_in_the_sheet_are_paid_for(
    monkeypatch: pytest.MonkeyPatch, folder: Path, failures: int, paid: int
) -> None:
    run = results(*(row(i, i >= failures) for i in range(60)))
    (folder / "run.json").write_text(json.dumps(run), encoding="utf-8")
    asked: list[str] = []

    def judge(_: object, texts: dict[str, Any]) -> dict[str, Any]:
        asked.append(texts["output"]["answer"])
        return {"output": json.dumps({"pass": False, "score": 0, "reason": "invented"})}

    monkeypatch.setattr(human_grades, "judge", judge)
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 0
    sheet = (folder / "sheet.csv").read_text(encoding="utf-8-sig")
    assert len(asked) == paid
    assert all(answer in sheet for answer in asked)


def test_a_sheet_being_graded_is_never_overwritten(
    monkeypatch: pytest.MonkeyPatch, folder: Path
) -> None:
    (folder / "sheet.csv").write_text("grades", encoding="utf-8")
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 2
    assert (folder / "sheet.csv").read_text(encoding="utf-8") == "grades"


@pytest.mark.parametrize("flags", [[], ["--rejudge"]])
def test_a_judge_outage_stops_the_sample(
    monkeypatch: pytest.MonkeyPatch, folder: Path, flags: list[str]
) -> None:
    judge_says(monkeypatch, False, f"{ERROR} APITimeoutError")
    with pytest.raises(RuntimeError, match="APITimeoutError"):
        command(monkeypatch, "sample", *flags, str(folder / "run.json"))
    assert not (folder / "sheet.csv").exists()


def test_a_new_round_leaves_out_what_was_already_graded(
    monkeypatch: pytest.MonkeyPatch, folder: Path
) -> None:
    judge_says(monkeypatch, False, "invented")
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 0
    first = json.loads((folder / "judge.json").read_text(encoding="utf-8"))
    (folder / "round-1").mkdir()
    for name in ("sheet.csv", "judge.json"):
        (folder / name).rename(folder / "round-1" / name)
    more = results(*(row(i, i >= 80) for i in range(120)))
    (folder / "run.json").write_text(json.dumps(more), encoding="utf-8")
    monkeypatch.setattr(human_grades, "REAL", 9)  # 9 of the 15 handwritten ones are used
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 0
    second = json.loads((folder / "judge.json").read_text(encoding="utf-8"))
    assert len(second) == 30
    assert not {r["answer"] for r in first.values()} & {r["answer"] for r in second.values()}


def test_rejudge_replaces_the_verdicts_of_an_older_rubric(
    monkeypatch: pytest.MonkeyPatch, folder: Path
) -> None:
    asked: list[str] = []

    def judge(_: object, texts: dict[str, Any]) -> dict[str, Any]:
        asked.append(texts["output"]["answer"])
        # The new rubric approves what the old one failed, except answers 0 to 9.
        answer = texts["output"]["answer"]
        passed = answer.startswith("answer") and int(answer.split()[1]) >= 10
        return {"output": json.dumps({"pass": passed, "score": 0, "reason": "r"})}

    run = results(*(row(i, i >= 20) for i in range(100)))
    (folder / "run.json").write_text(json.dumps(run), encoding="utf-8")
    monkeypatch.setattr(human_grades, "judge", judge)
    assert command(monkeypatch, "sample", "--rejudge", str(folder / "run.json")) == 0
    key = json.loads((folder / "judge.json").read_text(encoding="utf-8"))
    real = {
        int(r["answer"].split()[1]): r["judge"]
        for r in key.values()
        if r["answer"].startswith("answer")
    }
    assert len(key) == 30
    assert all(passed == (number >= 10) for number, passed in real.items())
    assert len(asked) == 20 + 30 + 7  # old failures, a capped share of the approved, handwritten


def test_a_key_left_behind_is_never_overwritten(
    monkeypatch: pytest.MonkeyPatch, folder: Path
) -> None:
    (folder / "judge.json").write_text("{}", encoding="utf-8")
    assert command(monkeypatch, "sample", str(folder / "run.json")) == 2
    assert (folder / "judge.json").read_text(encoding="utf-8") == "{}"


@pytest.mark.parametrize(("left", "calls"), [(6, 0), (7, 36)])
def test_too_few_handwritten_answers_stop_the_sample(
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    capsys: pytest.CaptureFixture[str],
    left: int,
    calls: int,
) -> None:
    asked: list[str] = []

    def judge(_: object, texts: dict[str, Any]) -> dict[str, Any]:
        asked.append(texts["output"]["answer"])
        return {"output": json.dumps({"pass": True, "score": 1, "reason": "r"})}

    monkeypatch.setattr(human_grades, "judge", judge)
    monkeypatch.setattr(human_grades, "load_handwritten", lambda: [("q", "r", "a")] * left)
    assert command(monkeypatch, "sample", "--rejudge", str(folder / "run.json")) == 2
    assert len(asked) == calls  # with 6 the shortage is known before anything is paid for
    assert f"{left} unused handwritten" in capsys.readouterr().err
    assert not (folder / "sheet.csv").exists()
