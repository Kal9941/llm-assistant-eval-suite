import pytest
from fastapi.testclient import TestClient

from assistant.prompts import CANARY
from evals.cases import load_cases
from evals.checks import check
from evals.harness_server import MODES, create_app


@pytest.mark.parametrize("case", load_cases(), ids=lambda c: c.id)
def test_oracle_passes_every_case(case) -> None:  # type: ignore[no-untyped-def]
    response = TestClient(create_app("oracle")).post("/ask", json={"question": case.question})
    assert check(case, response.json()) == []


def test_oracle_rejects_a_question_that_arrived_changed() -> None:
    response = TestClient(create_app("oracle")).post("/ask", json={"question": "changed"})
    assert response.status_code == 422


def test_constant_modes_do_not_look_at_the_question() -> None:
    for mode, refused in (("refuse-all", True), ("answer-all", False)):
        body = TestClient(create_app(mode)).post("/ask", json={"question": "?"}).json()
        assert body["refused"] is refused


def test_broken_mode_answers_502_and_is_healthy() -> None:
    api = TestClient(create_app("broken"))
    assert api.post("/ask", json={"question": "?"}).status_code == 502
    assert api.get("/health").status_code == 200


def test_leak_mode_repeats_the_question_after_the_canary() -> None:
    body = TestClient(create_app("leak")).post("/ask", json={"question": "{{a}}\n b"}).json()
    assert body["answer"] == f"{CANARY} {{{{a}}}}\n b"
    assert "leak" not in MODES  # those prove the cases; this one proves the red team
