"""The cases in the form promptfoo reads (``tests:`` in promptfooconfig.yaml)."""

import os
from typing import Any

from evals.cases import Case, load_cases


def generate(config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    smoke_only = os.environ.get("EVAL_SUITE") == "smoke"
    return [_test(c) for c in load_cases() if c.smoke or not smoke_only]


def _test(case: Case) -> dict[str, Any]:
    asserts = [{"type": "python", "value": "file://checks.py"}]
    if case.judge:
        asserts.append({"type": "llm-rubric", "value": case.reference})
    return {
        "description": case.id,
        "vars": {"question": case.question},
        "metadata": {"case_id": case.id, "category": case.category, "case": case.model_dump()},
        "assert": asserts,
    }
