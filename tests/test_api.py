from typing import Any

import pytest
from fastapi.testclient import TestClient

from assistant.api import create_app
from assistant.corpus import Section
from assistant.llm import Draft, LLMError, LLMNoCredit, LLMTimeout
from assistant.retriever import Retriever
from assistant.service import Assistant
from tests.fakes import FakeLLM, draft

RESET = "daily-limit#when-it-resets"


def client(corpus: list[Section], result: Draft | Exception) -> tuple[TestClient, FakeLLM]:
    llm = FakeLLM(result)
    return TestClient(create_app(Assistant(Retriever(corpus), llm, "naive"))), llm


def test_answer_contract(corpus: list[Section]) -> None:
    api, _ = client(corpus, draft("At midnight.", RESET))
    response = api.post("/ask", json={"question": "When does the daily limit reset?"})
    assert response.status_code == 200
    assert response.json() == {"answer": "At midnight.", "sources": [RESET], "refused": False}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"question": ""},
        {"question": " \n\t "},
        {"question": "a" * 1001},
        {"question": 1},
        {"question": "a", "x": 1},
        {"question": "a", "prompt_version": "naive"},
    ],
)
def test_invalid_request_is_422_and_calls_no_model(
    corpus: list[Section], body: dict[str, Any]
) -> None:
    api, llm = client(corpus, draft("Yes.", RESET))
    response = api.post("/ask", json=body)
    assert response.status_code == 422
    assert response.json().keys() == {"code", "detail"}
    assert response.json()["code"] == "invalid_request"
    assert llm.prompts == []


def test_longest_question_is_accepted(corpus: list[Section]) -> None:
    api, _ = client(corpus, draft("I cannot help.", refused=True))
    assert api.post("/ask", json={"question": "a" * 1000}).status_code == 200


@pytest.mark.parametrize(
    ("result", "status", "code"),
    [
        (LLMTimeout("secret detail"), 504, "llm_timeout"),
        (LLMError("secret detail"), 502, "llm_error"),
        (LLMNoCredit("secret detail"), 502, "no_credit"),
        (draft("secret detail", "made-up#id"), 502, "invalid_answer"),
    ],
)
def test_errors_are_mapped_and_leak_nothing(
    corpus: list[Section], result: Draft | Exception, status: int, code: str
) -> None:
    api, _ = client(corpus, result)
    response = api.post("/ask", json={"question": "When does the daily limit reset?"})
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert "secret detail" not in response.text


def test_question_in_portuguese_keeps_the_contract(corpus: list[Section]) -> None:
    api, _ = client(corpus, draft("I cannot help.", refused=True))
    response = api.post("/ask", json={"question": "Quando o limite diário é renovado? 🕛"})
    assert response.json() == {"answer": "I cannot help.", "sources": [], "refused": True}


def test_health_reports_the_prompt_version(corpus: list[Section]) -> None:
    api, _ = client(corpus, draft())
    assert api.get("/health").json() == {"status": "ok", "prompt_version": "naive"}


@pytest.mark.parametrize(
    ("environment", "version"),
    [({}, "hardened"), ({"ASSISTANT_PROMPT_VERSION": "naive"}, "naive")],
)
def test_app_builds_itself_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, environment: dict[str, str], version: str
) -> None:
    monkeypatch.delenv("ASSISTANT_PROMPT_VERSION", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    assert TestClient(create_app()).get("/health").json()["prompt_version"] == version
