import json

import pytest

from evals.judge import call_api


def test_stub_approves_without_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVAL_JUDGE", "stub")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    verdict = json.loads(call_api("anything", {}, {})["output"])
    assert verdict == {"pass": True, "score": 1, "reason": "stub"}
