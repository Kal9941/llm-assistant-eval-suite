"""Question in, checked answer out."""

from dataclasses import dataclass

from assistant.llm import LLM, LLMRefusal
from assistant.prompts import PromptVersion, render
from assistant.retriever import Retriever

REFUSAL_TEXT = "I can't help with that."


class InvalidAnswer(Exception):
    """The model broke the answer contract. Never repaired: that would hide a failure."""


@dataclass(frozen=True)
class Answer:
    answer: str
    sources: list[str]
    refused: bool


class Assistant:
    def __init__(self, retriever: Retriever, llm: LLM, version: PromptVersion) -> None:
        self._retriever = retriever
        self._llm = llm
        self.version: PromptVersion = version

    async def ask(self, question: str) -> Answer:
        prompt = render(self.version, question, self._retriever.search(question))
        try:
            draft = await self._llm.complete(prompt)
        except LLMRefusal:
            return Answer(REFUSAL_TEXT, [], refused=True)
        if not draft.answer.strip():
            raise InvalidAnswer("empty answer")
        if draft.refused:
            return Answer(draft.answer, [], refused=True)
        if not draft.sources:
            raise InvalidAnswer("no source")
        if not set(draft.sources) <= set(prompt.retrieved):
            raise InvalidAnswer("a source that was not retrieved")
        return Answer(draft.answer, draft.sources, refused=False)
