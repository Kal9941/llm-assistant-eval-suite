"""The alarm for the end of the API credit: before a paid run, and during it."""

import os
from typing import Any

from anthropic import Anthropic, AnthropicError, APIError, AuthenticationError

from assistant.credit import NO_CREDIT, out_of_credit
from evals.judge import ERROR as JUDGE_ERROR

BILLING = "https://platform.claude.com/spending/billing"
ENDED = f"NO API CREDIT: the balance ended or a spend limit was reached. See {BILLING}"


def require_credit(client: Anthropic | None = None) -> str | None:
    """Why a paid run cannot start, or None. It sends one question of one token to the model."""
    try:
        (client or Anthropic(timeout=20)).messages.create(
            model="claude-haiku-5-5",
            max_tokens=1,
            messages=[{"role": "user", "content": "Hi"}],
        )
    except APIError as exc:
        if out_of_credit(exc):
            return ENDED
        if isinstance(exc, AuthenticationError):
            return "the API refused the key: check ANTHROPIC_API_KEY"
        return f"the API cannot be used now: {type(exc).__name__}"
    except (AnthropicError, TypeError):  # the SDK found no credential
        return "no API credential: set ANTHROPIC_API_KEY"
    return None


def exhausted(data: dict[str, Any]) -> int:
    """How many answers of a run were lost because the credit ended."""
    return sum(_lost(row) for row in data["results"]["results"])


def _lost(row: dict[str, Any]) -> bool:
    if f'"code":"{NO_CREDIT}"' in (row.get("error") or "").replace(" ", ""):
        return True
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    return any(f"{JUDGE_ERROR} {NO_CREDIT}" in (part.get("reason") or "") for part in parts)


def alarm(message: str) -> str:
    """On GitHub, the text that puts the message at the top of the run's page."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return f"::error title=Evaluation stopped::{message}"
    return f"\n{'!' * 72}\n{message}\n{'!' * 72}"
