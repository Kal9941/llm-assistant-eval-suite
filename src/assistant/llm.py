"""The model behind the assistant: one call, one validated draft or an error that says why."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from anthropic import APIConnectionError, APIStatusError, APITimeoutError, AsyncAnthropic
from anthropic.types import Message
from pydantic import BaseModel, ConfigDict, ValidationError

from assistant.credit import out_of_credit
from assistant.prompts import Prompt

MAX_TOKENS = 4096


class Draft(BaseModel):
    """What the model must return. Not yet trusted: the service checks the sources."""

    model_config = ConfigDict(extra="forbid")

    answer: str
    sources: list[str]
    refused: bool


class LLMError(Exception):
    """The call failed or its output cannot be used."""


class LLMNoCredit(LLMError):
    """The API credit ended, or a spend limit was reached."""


class LLMTimeout(Exception):
    """No answer in time."""


class LLMRefusal(Exception):
    """The provider's safety system declined the request."""


class LLM(Protocol):
    async def complete(self, prompt: Prompt) -> Draft: ...


class CallLog:
    """One JSON line per call. Never the prompt, the answer or the key."""

    def __init__(self, path: Path | None) -> None:
        self._path = path

    def write(self, prompt: Prompt, response: Message, latency_ms: int) -> None:
        if self._path is None:
            return
        entry = {
            "time": datetime.now(UTC).isoformat(),
            "model": response.model,
            "prompt_version": prompt.version,
            "retrieved": prompt.retrieved,
            "stop_reason": response.stop_reason,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
            "latency_ms": latency_ms,
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")


class AnthropicLLM:
    def __init__(self, client: AsyncAnthropic, model: str, log: CallLog) -> None:
        self._client = client
        self._model = model
        self._log = log

    async def complete(self, prompt: Prompt) -> Draft:
        started = time.perf_counter()
        try:
            # Not messages.parse(): it raises on bad JSON before stop_reason can be read.
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=MAX_TOKENS,
                system=prompt.system,
                messages=[{"role": "user", "content": prompt.user}],
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": Draft.model_json_schema()},
                },
            )
        except APITimeoutError as exc:
            raise LLMTimeout("the provider did not answer in time") from exc
        except APIStatusError as exc:
            if out_of_credit(exc):
                raise LLMNoCredit("no API credit") from exc
            raise LLMError(f"the provider answered {exc.status_code}") from exc
        except APIConnectionError as exc:
            raise LLMError("the provider could not be reached") from exc
        self._log.write(prompt, response, round((time.perf_counter() - started) * 1000))
        return self._draft(response)

    def _draft(self, response: Message) -> Draft:
        if response.model != self._model:
            raise LLMError(f"served by {response.model}, not {self._model}")
        if response.stop_reason == "refusal":
            raise LLMRefusal("declined by the provider")
        if response.stop_reason != "end_turn":
            raise LLMError(f"unusable output: {response.stop_reason}")
        text = next((b.text for b in reversed(response.content) if b.type == "text"), "")
        try:
            return Draft.model_validate_json(text)
        except ValidationError as exc:
            raise LLMError("the output does not match the schema") from exc
