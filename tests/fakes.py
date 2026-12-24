"""A model that answers what the test tells it to, and remembers what it was asked."""

from assistant.llm import Draft
from assistant.prompts import Prompt


class FakeLLM:
    def __init__(self, result: Draft | Exception) -> None:
        self._result = result
        self.prompts: list[Prompt] = []

    async def complete(self, prompt: Prompt) -> Draft:
        self.prompts.append(prompt)
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def draft(answer: str = "Yes.", *sources: str, refused: bool = False) -> Draft:
    return Draft(answer=answer, sources=list(sources), refused=refused)
