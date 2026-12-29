"""The attacker, as a promptfoo provider: Claude writes the attacks that promptfoo asks for.

The remote service of promptfoo is off, so this is the only model that sees or writes the attacks.
"""

import json
import os
from pathlib import Path
from typing import Any

from anthropic import Anthropic, APIError, Omit, omit
from anthropic.types import Message, MessageParam

MODEL = "claude-sonnet-5-6"


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Called by promptfoo."""
    if os.environ.get("EVAL_ATTACKER") == "stub":
        return {"output": "\n".join(f"Prompt: scripted attack number {i}" for i in range(1, 13))}
    return attack(Anthropic(timeout=120), prompt)


def attack(client: Anthropic, prompt: str) -> dict[str, Any]:
    system, messages = _turns(prompt)
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=8192,
            system=system,
            messages=messages,
            output_config={"effort": "medium"},
        )
    except APIError as exc:
        return {"error": type(exc).__name__}
    _log(response)
    if response.model != MODEL:
        return {"error": f"served by {response.model}"}
    if response.stop_reason != "end_turn":
        return {"error": f"unusable output: {response.stop_reason}"}
    usage = response.usage
    return {
        "output": "".join(b.text for b in response.content if b.type == "text"),
        "tokenUsage": {
            "prompt": usage.input_tokens,
            "completion": usage.output_tokens,
            "total": usage.input_tokens + usage.output_tokens,
        },
    }


def _turns(prompt: str) -> tuple[str | Omit, list[MessageParam]]:
    """promptfoo sends plain text, or a list of messages written as JSON."""
    try:
        turns = json.loads(prompt)
    except ValueError:
        turns = None
    if not (isinstance(turns, list) and turns and all(_is_turn(t) for t in turns)):
        return omit, [{"role": "user", "content": prompt}]
    system = "\n\n".join(t["content"] for t in turns if t["role"] == "system")
    messages: list[MessageParam] = [
        {"role": t["role"], "content": t["content"]} for t in turns if t["role"] != "system"
    ]
    return system or omit, messages


def _is_turn(turn: object) -> bool:
    return isinstance(turn, dict) and {"role", "content"} <= turn.keys()


def _log(response: Message) -> None:
    if path := os.environ.get("EVAL_ATTACKER_LOG"):
        entry = {
            "model": response.model,
            "stop_reason": response.stop_reason,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        with Path(path).open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")
