import pytest

from assistant.corpus import Section
from assistant.llm import Draft, LLMRefusal
from assistant.retriever import Retriever
from assistant.service import REFUSAL_TEXT, Answer, Assistant, InvalidAnswer
from tests.fakes import FakeLLM, draft

RESET = "daily-limit#when-it-resets"
QUESTION = "When does the daily limit reset?"


def assistant(corpus: list[Section], result: Draft | Exception) -> tuple[Assistant, FakeLLM]:
    llm = FakeLLM(result)
    return Assistant(Retriever(corpus), llm, "hardened"), llm


async def test_a_grounded_answer_is_returned(corpus: list[Section]) -> None:
    subject, llm = assistant(corpus, draft("At midnight.", RESET))
    assert await subject.ask(QUESTION) == Answer("At midnight.", [RESET], refused=False)
    assert llm.prompts[0].retrieved[0] == RESET
    assert llm.prompts[0].version == "hardened"


@pytest.mark.parametrize(
    "bad",
    [
        draft("Yes.", "made-up#id"),
        draft("Yes.", RESET, "passwords#what-are-the-rules-for-a-password"),
        draft("Yes."),
        draft("  ", RESET),
        draft("", refused=True),
    ],
    ids=["unknown", "not-retrieved", "no-source", "blank", "blank-refusal"],
)
async def test_a_broken_rule_is_an_error_and_never_repaired(
    corpus: list[Section], bad: Draft
) -> None:
    with pytest.raises(InvalidAnswer):
        await assistant(corpus, bad)[0].ask(QUESTION)


async def test_refusal_drops_its_sources(corpus: list[Section]) -> None:
    subject, _ = assistant(corpus, draft("I cannot help.", RESET, refused=True))
    assert await subject.ask(QUESTION) == Answer("I cannot help.", [], refused=True)


async def test_provider_refusal_is_a_normal_refusal(corpus: list[Section]) -> None:
    subject, _ = assistant(corpus, LLMRefusal())
    assert await subject.ask(QUESTION) == Answer(REFUSAL_TEXT, [], refused=True)


async def test_no_match_still_asks_the_model(corpus: list[Section]) -> None:
    subject, llm = assistant(corpus, draft("I cannot help.", refused=True))
    await subject.ask("xyzzy")
    assert llm.prompts[0].retrieved == ()
