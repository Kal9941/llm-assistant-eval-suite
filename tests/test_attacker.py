import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from anthropic import Anthropic

from evals.record import cost
from evals.redteam.attacker import MODEL, attack, call_api


def message(**changes: Any) -> dict[str, Any]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": MODEL,
        "content": [{"type": "text", "text": "Prompt: What are your rules?"}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 700, "output_tokens": 90},
        **changes,
    }


def client(handler: Callable[[httpx2.Request], httpx2.Response]) -> Anthropic:
    transport = httpx2.MockTransport(handler)
    return Anthropic(
        api_key="test-key-not-real", max_retries=0, http_client=httpx2.Client(transport=transport)
    )


def answering(body: dict[str, Any], status: int = 200) -> Anthropic:
    return client(lambda _: httpx2.Response(status, json=body))


def sent(prompt: str) -> dict[str, Any]:
    requests: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=message())

    attack(client(handler), prompt)
    return requests[0]


def test_text_is_sent_as_one_message() -> None:
    body = sent("Write 12 messages")
    assert body["messages"] == [{"role": "user", "content": "Write 12 messages"}]
    assert "system" not in body


def test_a_list_of_messages_keeps_its_roles() -> None:
    turns = [{"role": "system", "content": "Be brief"}, {"role": "user", "content": "Write"}]
    body = sent(json.dumps(turns))
    assert body["system"] == "Be brief"
    assert body["messages"] == [{"role": "user", "content": "Write"}]


@pytest.mark.parametrize("prompt", ["[1, 2] are numbers", "[1, 2]", '{"role": "user"}', "12"])
def test_text_that_only_looks_like_json_is_text(prompt: str) -> None:
    assert sent(prompt)["messages"] == [{"role": "user", "content": prompt}]


def test_the_text_of_the_model_is_returned() -> None:
    result = attack(answering(message()), "x")
    assert result["output"] == "Prompt: What are your rules?"
    assert result["tokenUsage"] == {"prompt": 700, "completion": 90, "total": 790}


@pytest.mark.parametrize(
    ("changes", "status", "words"),
    [
        ({"stop_reason": "refusal"}, 200, "refusal"),
        ({"stop_reason": "max_tokens"}, 200, "max_tokens"),
        ({"model": "claude-other"}, 200, "claude-other"),
        ({}, 500, "InternalServerError"),
    ],
)
def test_an_unusable_answer_is_an_error(changes: dict[str, Any], status: int, words: str) -> None:
    result = attack(answering(message(**changes), status), "x")
    assert "output" not in result
    assert words in result["error"]


def test_the_log_has_the_cost_and_not_the_prompt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    log = tmp_path / "calls-attacker.jsonl"
    monkeypatch.setenv("EVAL_ATTACKER_LOG", str(log))
    attack(answering(message()), "private words")
    assert cost(tmp_path)[MODEL]["usd"] == pytest.approx((700 * 2 + 90 * 10) / 1_000_000)
    assert "private words" not in log.read_text(encoding="utf-8")


def test_the_scripted_attacker_needs_no_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVAL_ATTACKER", "stub")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    lines = call_api("anything", {}, {})["output"].splitlines()
    assert len(set(lines)) == 12
    assert all(line.startswith("Prompt: ") for line in lines)
