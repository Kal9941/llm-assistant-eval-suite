"""The real SDK over a fake transport: what is sent, and what each kind of answer becomes."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from anthropic import AsyncAnthropic

from assistant.llm import (
    AnthropicLLM,
    CallLog,
    Draft,
    LLMError,
    LLMNoCredit,
    LLMRefusal,
    LLMTimeout,
)
from assistant.prompts import Prompt

MODEL = "claude-haiku-5-5"
KEY = "test-key-not-real"
PROMPT = Prompt(system="SYSTEM TEXT", user="USER TEXT", version="hardened", retrieved=("a#1",))
DRAFT = {"answer": "Yes.", "sources": ["a#1"], "refused": False}


def message(text: str | None = None, **changes: Any) -> dict[str, Any]:
    content = [{"type": "thinking", "thinking": "", "signature": "s"}]
    content.append({"type": "text", "text": json.dumps(DRAFT) if text is None else text})
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": MODEL,
        "content": content,
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30},
        **changes,
    }


def llm(
    handler: Callable[[httpx2.Request], httpx2.Response], log: Path | None = None
) -> AnthropicLLM:
    client = AsyncAnthropic(
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)),
    )
    return AnthropicLLM(client, MODEL, CallLog(log))


def answering(body: dict[str, Any], status: int = 200) -> Callable[..., httpx2.Response]:
    return lambda _: httpx2.Response(status, json=body)


async def test_a_good_answer_becomes_a_draft() -> None:
    assert await llm(answering(message())).complete(PROMPT) == Draft(**DRAFT)


async def test_request_uses_the_agreed_parameters() -> None:
    sent: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.update(json.loads(request.content))
        return httpx2.Response(200, json=message())

    await llm(handler).complete(PROMPT)
    assert (sent["model"], sent["max_tokens"]) == (MODEL, 4096)
    assert sent["output_config"]["effort"] == "low"
    schema = sent["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"answer", "sources", "refused"}
    assert sent["system"] == "SYSTEM TEXT"
    assert sent["messages"] == [{"role": "user", "content": "USER TEXT"}]
    assert not {"temperature", "top_p", "top_k", "fallbacks"} & sent.keys()


async def test_refusal_stop_reason_raises_llm_refusal() -> None:
    with pytest.raises(LLMRefusal):
        await llm(answering(message(text="", stop_reason="refusal"))).complete(PROMPT)


@pytest.mark.parametrize(
    "body",
    [
        message(text='{"answer": "Ye', stop_reason="max_tokens"),
        message(stop_reason="max_tokens"),
        message(text="not json"),
        message(text='{"answer": "Yes."}'),
        message(content=[]),
        message(model="claude-other"),
    ],
    ids=["cut", "cut-but-valid", "not-json", "missing-field", "no-text", "other-model"],
)
async def test_unusable_output_raises_llm_error(body: dict[str, Any]) -> None:
    with pytest.raises(LLMError):
        await llm(answering(body)).complete(PROMPT)


async def test_timeout_raises_llm_timeout() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("slow", request=request)

    with pytest.raises(LLMTimeout):
        await llm(handler).complete(PROMPT)


async def test_connection_failure_raises_llm_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    with pytest.raises(LLMError):
        await llm(handler).complete(PROMPT)


async def test_api_error_raises_llm_error_without_provider_text() -> None:
    body = {"type": "error", "error": {"type": "api_error", "message": "internal hint"}}
    with pytest.raises(LLMError) as caught:
        await llm(answering(body, 500)).complete(PROMPT)
    assert "internal hint" not in str(caught.value)
    assert "500" in str(caught.value)


async def test_log_line_has_usage_and_no_prompt_or_key(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "calls.jsonl"
    client = llm(answering(message()), path)
    await client.complete(PROMPT)
    await client.complete(PROMPT)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    entry = json.loads(lines[0])
    assert entry.keys() == {
        "time",
        "model",
        "prompt_version",
        "retrieved",
        "stop_reason",
        "input_tokens",
        "output_tokens",
        "latency_ms",
    }
    assert (entry["input_tokens"], entry["output_tokens"]) == (120, 30)
    assert not any(secret in lines[0] for secret in (KEY, "SYSTEM TEXT", "USER TEXT"))


async def test_unusable_output_is_logged_too(tmp_path: Path) -> None:
    path = tmp_path / "calls.jsonl"
    with pytest.raises(LLMRefusal):
        await llm(answering(message(text="", stop_reason="refusal")), path).complete(PROMPT)
    assert json.loads(path.read_text(encoding="utf-8"))["stop_reason"] == "refusal"


async def test_lack_of_credit_has_its_own_error() -> None:
    error = {"type": "error", "error": {"type": "billing_error", "message": "x"}}
    with pytest.raises(LLMNoCredit):
        await llm(answering(error, 402)).complete(PROMPT)
