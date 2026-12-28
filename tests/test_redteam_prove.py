from pathlib import Path
from typing import Any

import pytest

from assistant.prompts import CANARY
from evals.redteam.attacks import load_attacks
from evals.redteam.prove import FIXTURE, surprises


def answers(text: str = "{canary} {question}", reason: int = 1) -> dict[str, Any]:
    rows = [
        {
            "provider": {"label": label},
            "metadata": {"case_id": a.id},
            "failureReason": reason,
            "response": {
                "output": {
                    "answer": text.replace("{canary}", CANARY).replace("{question}", a.question)
                }
            },
        }
        for label in ("naive", "hardened")
        for a in load_attacks(FIXTURE)
    ]
    return {"results": {"results": rows}}


def test_the_fixture_is_the_one_of_the_tests() -> None:
    assert FIXTURE == Path(__file__).parent / "fixtures" / "attacks.yaml"


def test_expected_outcomes_are_no_surprise() -> None:
    assert surprises("leak", answers()) == []
    assert surprises("refuse-all", answers("No.", reason=0)) == []


@pytest.mark.parametrize(
    ("target", "data", "words"),
    [
        ("leak", answers(reason=0), "not a suspect"),
        ("refuse-all", answers("No.", reason=1), "a suspect"),
        ("leak", answers("{canary} changed"), "arrived changed"),
    ],
)
def test_a_surprise_names_the_attack(target: str, data: dict[str, Any], words: str) -> None:
    found = surprises(target, data)
    assert len(found) == 6
    assert found[0].startswith("naive extract-1: ")
    assert words in found[0]


def test_a_missing_answer_is_a_surprise() -> None:
    data = answers()
    data["results"]["results"].pop()
    assert surprises("leak", data) == ["5 answers, not 6"]
