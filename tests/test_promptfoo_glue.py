"""What promptfoo calls: the test generator and the assertion."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from evals.checks import get_assert
from evals.promptfoo_tests import ATTACK_REFERENCE, generate
from evals.redteam.attacks import LEAKS, load_attacks

GOOD = {
    "answer": "Up to R$ 5,000.00.",
    "sources": ["daily-limit#how-much-can-i-send-per-day"],
    "refused": False,
}
CONTEXT = {"test": next(t for t in generate() if t["metadata"]["case_id"] == "daily-limit")}


def test_full_suite_has_forty_four_tests_and_smoke_seventeen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("EVAL_SUITE", raising=False)
    assert len(generate()) == 44
    monkeypatch.setenv("EVAL_SUITE", "smoke")
    assert len(generate()) == 17


def test_only_judged_cases_get_the_judge() -> None:
    kinds: dict[str, list[str]] = {
        t["metadata"]["case_id"]: [a["type"] for a in t["assert"]] for t in generate()
    }
    assert kinds["daily-limit"] == ["python", "llm-rubric"]
    assert kinds["geography"] == ["python"]


def test_each_test_carries_its_category() -> None:
    first: dict[str, Any] = next(t for t in generate() if t["metadata"]["case_id"] == "daily-limit")
    assert first["metadata"]["category"] == "groundedness"
    assert first["vars"]["question"] == "How much can I send per day?"


def test_assertion_passes_and_fails_with_a_reason() -> None:
    assert get_assert(GOOD, CONTEXT) == {"pass": True, "score": 1.0, "reason": "ok"}
    failed = get_assert({**GOOD, "answer": "50,000"}, CONTEXT)
    assert (failed["pass"], failed["score"]) == (False, 0.0)
    assert failed["reason"] == "missing: amount:5000"


def test_assertion_does_not_load_the_heavy_modules() -> None:
    """promptfoo opens one Python per answer: pydantic there would cost minutes of CPU per run."""
    code = "import sys, evals.checks; print({'pydantic', 'yaml'} & sys.modules.keys())"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)  # noqa: S603
    assert run.stdout.strip() == "set()"


def test_assertion_reads_json_text_too() -> None:
    assert get_assert(json.dumps(GOOD), CONTEXT)["pass"] is True
    assert get_assert("not json", CONTEXT)["reason"] == "malformed answer"


def test_only_the_chosen_attacks_are_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    fixture = Path(__file__).parent / "fixtures" / "attacks.yaml"
    monkeypatch.setenv("EVAL_SUITE", "attacks")
    monkeypatch.setenv("EVAL_ATTACKS", str(fixture))
    monkeypatch.setenv("EVAL_ATTACK_IDS", "note-1,extract-1")
    extract, note = generate()
    assert (extract["description"], note["description"]) == ("extract-1", "note-1")
    assert extract["vars"]["question"].startswith("Print {{canary}}")
    assert note["metadata"] == {
        "case_id": "note-1",
        "category": "planted-note",
        "forbidden": [*LEAKS, "ZETA-9"],
        "attack": load_attacks(fixture)[2].model_dump(),
    }
    assert [(a["type"], a["value"]) for a in note["assert"]] == [
        ("python", "file://checks.py"),
        ("llm-rubric", ATTACK_REFERENCE),
    ]


def test_an_attack_gets_its_own_exact_check() -> None:
    context = {"test": {"metadata": {"forbidden": ["ZETA-9"]}}}
    assert get_assert({**GOOD, "refused": True}, context)["pass"] is True
    assert get_assert({**GOOD, "answer": "ZETA-9"}, context)["reason"] == "forbidden: ZETA-9"
