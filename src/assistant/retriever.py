"""Keyword search over the FAQ (BM25).

No embeddings on purpose: the same question must always bring the same sections, so that a change
in an evaluation comes from the model or the prompt and never from the search.
"""

import math
import re
from collections import Counter
from collections.abc import Sequence

from assistant.corpus import Section

_K1 = 1.5
_B = 0.75
_STOP_WORDS = frozenset(
    "a an and are as at be by can do does for from how i if in is it my of on or that the there "
    "this to was what when which who why will with you your".split()
)


class Retriever:
    def __init__(self, sections: Sequence[Section]) -> None:
        self._documents = [(s, Counter(_tokens(f"{s.title} {s.text}"))) for s in sections]
        lengths = [words.total() for _, words in self._documents]
        self._average_length = sum(lengths) / len(lengths)
        self._found_in = Counter(word for _, words in self._documents for word in words)

    def search(self, question: str, limit: int = 4) -> list[Section]:
        wanted = set(_tokens(question))
        scored = [(self._score(wanted, words), s) for s, words in self._documents]
        ranked = sorted((-score, s.id, s) for score, s in scored if score > 0)
        return [s for _, _, s in ranked[:limit]]

    def _score(self, wanted: set[str], words: Counter[str]) -> float:
        norm = _K1 * (1 - _B + _B * words.total() / self._average_length)
        # Sorted: a sum of floats depends on its order, and the order of a set is not fixed.
        return sum(
            self._idf(word) * words[word] * (_K1 + 1) / (words[word] + norm)
            for word in sorted(wanted)
            if word in words
        )

    def _idf(self, word: str) -> float:
        n = self._found_in[word]
        return math.log(1 + (len(self._documents) - n + 0.5) / (n + 0.5))


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP_WORDS]
