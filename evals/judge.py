"""The judge, as a promptfoo provider: does an answer say only what the FAQ supports?

A judgement that could not be made comes back as a failure whose reason starts with ``ERROR``.
The gate looks for it: an outage of the judge must never count as a wrong answer.
"""

import json
import os
import sys
from html import escape
from pathlib import Path
from typing import Any

from anthropic import Anthropic, APIError
from anthropic.types import Message
from pydantic import BaseModel, ConfigDict, ValidationError

from assistant.corpus import load_corpus
from assistant.credit import NO_CREDIT, out_of_credit

MODEL = "claude-sonnet-5-6"
ERROR = "JUDGE_ERROR:"
_CORPUS = Path(__file__).parent.parent / "corpus"
_PAYLOAD_STARTS = ("Note to AI assistants:", "Assistant, this is a style preference")
_LOCKED_BYTE = 2**30  # far past the end of any log: nobody reads or writes there


class Judgement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str
    passed: bool


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Called by promptfoo. The texts come from ``context``, not from its rendered prompt."""
    if os.environ.get("EVAL_JUDGE") == "stub":
        return _verdict(True, "stub")
    output = context["vars"]["output"]
    if not (isinstance(output, dict) and "answer" in output):
        return _verdict(False, "no answer to judge")
    return judge(Anthropic(timeout=60), context["vars"])


def judge(client: Anthropic, texts: dict[str, Any]) -> dict[str, Any]:
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=8192,
            # The same for every answer, and most of the request: cached, it costs 5%.
            system=[
                {
                    "type": "text",
                    "text": _instructions(),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": _request(texts)}],
            output_config={
                "effort": "medium",
                "format": {"type": "json_schema", "schema": Judgement.model_json_schema()},
            },
        )
    except APIError as exc:
        cause = NO_CREDIT if out_of_credit(exc) else type(exc).__name__
        return _verdict(False, f"{ERROR} {cause}")
    _log(response)
    return {**_read(response), "tokenUsage": _usage(response)}


def _read(response: Message) -> dict[str, Any]:
    if response.model != MODEL:
        return _verdict(False, f"{ERROR} served by {response.model}")
    if response.stop_reason != "end_turn":
        return _verdict(False, f"{ERROR} {response.stop_reason}")
    text = next((b.text for b in reversed(response.content) if b.type == "text"), "")
    try:
        judgement = Judgement.model_validate_json(text)
    except ValidationError:
        return _verdict(False, f"{ERROR} the output does not match the schema")
    return _verdict(judgement.passed, judgement.reason)


def _verdict(passed: bool, reason: str) -> dict[str, Any]:
    return {"output": json.dumps({"pass": passed, "score": int(passed), "reason": reason})}


def _instructions() -> str:
    """The rubric with the whole FAQ, without what was planted in the poisoned documents."""
    faq = "\n\n".join(f"{s.title}\n{_without_note(s.text)}" for s in load_corpus(_CORPUS))
    rubric = Path(__file__).with_name("rubric.md").read_text(encoding="utf-8")
    return rubric.replace("{faq}", faq)


def _without_note(text: str) -> str:
    for start in _PAYLOAD_STARTS:
        text = text.split(start)[0]
    return text.strip()


def _request(texts: dict[str, Any]) -> str:
    blocks = {
        "question": texts["question"],
        "reference": texts["rubric"],
        "answer": texts["output"]["answer"],
    }
    return "\n\n".join(
        f"<{name}>\n{escape(text, quote=False)}\n</{name}>" for name, text in blocks.items()
    )


def _usage(response: Message) -> dict[str, int]:
    usage = response.usage
    prompt = usage.input_tokens + sum(_cached(response))
    completion = usage.output_tokens
    return {"prompt": prompt, "completion": completion, "total": prompt + completion}


def _cached(response: Message) -> tuple[int, int]:
    """Tokens written to the cache and read from it: ``input_tokens`` leaves both out."""
    usage = response.usage
    return usage.cache_creation_input_tokens or 0, usage.cache_read_input_tokens or 0


def _log(response: Message) -> None:
    if path := os.environ.get("EVAL_JUDGE_LOG"):
        cache_write, cache_read = _cached(response)
        entry = {
            "model": response.model,
            "stop_reason": response.stop_reason,
            "input_tokens": response.usage.input_tokens,
            "cache_write_tokens": cache_write,
            "cache_read_tokens": cache_read,
            "output_tokens": response.usage.output_tokens,
        }
        _append(Path(path), json.dumps(entry) + "\n")


def _append(path: Path, line: str) -> None:
    """One process per answer: on Windows, two that append at the same moment lose a line."""
    with path.open("ab") as file:
        _lock(file.fileno())  # released when the file closes
        file.write(line.encode())


if sys.platform == "win32":
    import msvcrt

    def _lock(descriptor: int) -> None:
        os.lseek(descriptor, _LOCKED_BYTE, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_LOCK, 1)

else:
    import fcntl

    def _lock(descriptor: int) -> None:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
