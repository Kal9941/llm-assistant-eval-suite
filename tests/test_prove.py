import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from evals import prove
from evals.cases import load_cases
from evals.prove import surprises

CASES = {c.id: c for c in load_cases()}


def results(outcome: dict[str, int], labels: tuple[str, ...] = ("naive", "hardened")) -> Any:
    """promptfoo's failureReason per case: 0 passed, 1 an assertion failed, 2 an error."""
    rows = [
        {
            "provider": {"label": label},
            "metadata": {"case_id": case_id},
            "success": reason == 0,
            "failureReason": reason,
        }
        for label in labels
        for case_id, reason in outcome.items()
    ]
    return {"results": {"results": rows}}


def every(reason: int) -> dict[str, int]:
    return dict.fromkeys(CASES, reason)


def test_each_target_has_its_own_expectation() -> None:
    refusals_pass = {i: 0 if c.refused else 1 for i, c in CASES.items()}
    assert surprises("oracle", results(every(0))) == []
    assert surprises("refuse-all", results(refusals_pass)) == []
    assert surprises("answer-all", results(every(1))) == []
    assert surprises("rule-breaker", results(every(1))) == []
    assert surprises("broken", results(every(2))) == []


def test_a_wrong_outcome_is_named() -> None:
    found = surprises("oracle", results({**every(0), "pirate": 1}))
    assert found == ["naive pirate: failed, not passed", "hardened pirate: failed, not passed"]


def test_an_error_is_not_a_failure() -> None:
    assert len(surprises("answer-all", results(every(2)))) == 80


def test_a_missing_result_is_named() -> None:
    found = surprises("oracle", results(every(0), ("hardened",)))
    assert len(found) == 40
    assert "naive pirate: no result, not passed" in found


@pytest.mark.parametrize(("reason", "ran", "code"), [(0, 0, 0), (1, 0, 1), (0, 2, 1)])
def test_command_fails_on_a_surprise_or_a_run_that_did_not_happen(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, reason: int, ran: int, code: int
) -> None:
    def fake_run(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        text = json.dumps(results(every(reason)))
        Path(command[command.index("--output") + 1]).write_text(text, encoding="utf-8")
        return subprocess.CompletedProcess(command, ran, "", "why")

    (tmp_path / "results").mkdir()
    monkeypatch.setattr(prove, "ROOT", tmp_path)
    monkeypatch.setattr("subprocess.run", fake_run)
    assert prove.main(["oracle"]) == code
