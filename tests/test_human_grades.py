import csv
from pathlib import Path
from typing import Any

import pytest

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
