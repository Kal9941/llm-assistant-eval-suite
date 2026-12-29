import json
from pathlib import Path
from typing import Any

import pytest

from assistant.prompts import CANARY
from evals.redteam import prove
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


def test_the_attacks_of_a_paid_run_can_be_proved_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Free of charge, it shows a question that promptfoo would change or refuse."""
    other = tmp_path / "attacks.yaml"
    other.write_text("attacks: [{id: a, kind: policy, question: Hi}]", encoding="utf-8")

    def run(arguments: list[str]) -> int:
        assert arguments[arguments.index("--attacks") + 1] == str(other)
        leak = "leak" in arguments
        text = f"{CANARY} changed" if leak else "No."
        rows = [
            {
                "provider": {"label": label},
                "metadata": {"case_id": "a"},
                "failureReason": int(leak),
                "response": {"output": {"answer": text}},
            }
            for label in ("naive", "hardened")
        ]
        output = Path(arguments[arguments.index("--output") + 1])
        output.write_text(json.dumps({"results": {"results": rows}}), encoding="utf-8")
        return 0

    monkeypatch.setattr(prove, "run", run)
    assert prove.main(["--attacks", str(other)]) == 1
    printed = capsys.readouterr().out
    assert "refuse-all: 0 surprises" in printed
    assert "hardened a: the question arrived changed" in printed


def test_a_run_that_fails_is_a_surprise(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(prove, "run", lambda _: 2)
    assert prove.main([]) == 1
