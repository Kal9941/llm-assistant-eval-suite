from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest

from assistant.credit import out_of_credit
from evals.credit import ENDED, alarm, exhausted, require_credit
from evals.judge import ERROR, judge

TEXTS = {"question": "q", "rubric": "r", "output": {"answer": "a"}}


def failure(status: int, kind: str, message: str, code: str | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"type": kind, "message": message}
    if code:
        error["details"] = {"error_code": code}
    return {"status_code": status, "json": {"type": "error", "error": error}}


TOO_LOW = failure(
    400,
    "invalid_request_error",
    "Your credit balance is too low to access the Anthropic API. "
    "Please go to Plans & Billing to upgrade or purchase credits.",
)
NO_CREDIT = {
    "balance": TOO_LOW,
    "billing": failure(402, "billing_error", "x"),
    "monthly-cap": failure(429, "rate_limit_error", "x", "enforced_spend_limit_reached"),
    "own-limit": failure(
        400, "invalid_request_error", "You have reached your specified API usage limits. x"
    ),
    "workspace-limit": failure(
        400,
        "invalid_request_error",
        "You have reached your specified workspace API usage limits. x",
    ),
}
OTHER = {
    "bad-request": failure(400, "invalid_request_error", "max_tokens: field required"),
    "rate-limit": failure(429, "rate_limit_error", "slow down"),
    "overloaded": failure(529, "overloaded_error", "x"),
}


def client(answer: dict[str, Any]) -> anthropic.Anthropic:
    handler: Callable[[httpx2.Request], httpx2.Response] = lambda _: httpx2.Response(**answer)  # noqa: E731
    transport = httpx2.MockTransport(handler)
    return anthropic.Anthropic(
        api_key="test-key-not-real", max_retries=0, http_client=httpx2.Client(transport=transport)
    )


def raised(answer: dict[str, Any]) -> anthropic.APIError:
    with pytest.raises(anthropic.APIError) as caught:
        client(answer).messages.create(model="m", max_tokens=1, messages=[])
    return caught.value


@pytest.mark.parametrize("answer", NO_CREDIT.values(), ids=NO_CREDIT)
def test_every_way_of_running_out_is_recognized(answer: dict[str, Any]) -> None:
    assert out_of_credit(raised(answer))


@pytest.mark.parametrize("answer", OTHER.values(), ids=OTHER)
def test_other_failures_are_not_called_lack_of_credit(answer: dict[str, Any]) -> None:
    assert not out_of_credit(raised(answer))


def test_a_run_does_not_start_without_credit() -> None:
    assert require_credit(client(TOO_LOW)) == ENDED


def test_a_refused_key_is_named_and_not_shown() -> None:
    problem = str(require_credit(client(failure(401, "authentication_error", "x"))))
    assert "key" in problem
    assert "test-key-not-real" not in problem


def test_any_other_failure_stops_the_run_too() -> None:
    assert "OverloadedError" in str(require_credit(client(OTHER["overloaded"])))


def test_with_credit_there_is_no_problem() -> None:
    message: dict[str, Any] = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [],
        "stop_reason": "max_tokens",
        "stop_sequence": None,
        "usage": {"input_tokens": 8, "output_tokens": 1},
    }
    assert require_credit(client({"status_code": 200, "json": message})) is None


def test_judge_says_when_the_credit_ran_out() -> None:
    assert f"{ERROR} no_credit" in judge(client(TOO_LOW), TEXTS)["output"]


def row(error: str = "", reason: str = "ok") -> dict[str, Any]:
    return {"error": error, "gradingResult": {"componentResults": [{"reason": reason}]}}


def test_answers_lost_for_lack_of_credit_are_counted() -> None:
    lost = 'HTTP call failed with status 502: {"code":"no_credit","detail":"x"}'
    rows = [row(), row(error=lost), row(reason=f"{ERROR} no_credit"), row(error="other")]
    assert exhausted({"results": {"results": rows}}) == 2


def test_an_answer_that_never_came_has_no_grading() -> None:
    assert exhausted({"results": {"results": [{"gradingResult": None}]}}) == 0


def test_without_a_credential_the_run_does_not_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    assert "no API credential" in str(require_credit())


@pytest.mark.parametrize(("on_github", "start"), [("true", "::error"), ("", "\n!!!")])
def test_the_alarm_is_hard_to_miss(
    monkeypatch: pytest.MonkeyPatch, on_github: str, start: str
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", on_github)
    assert alarm("NO API CREDIT").startswith(start)


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_the_balance_text_counts_with_any_status(status: int) -> None:
    """The documentation gives the text of this error, and not its status."""
    answer = {**TOO_LOW, "status_code": status}
    assert out_of_credit(raised(answer))
    assert require_credit(client(answer)) == ENDED


def test_a_limit_named_inside_another_message_is_not_lack_of_credit() -> None:
    text = "metadata: you have reached your specified API usage limits is too long"
    assert not out_of_credit(raised(failure(400, "invalid_request_error", text)))
