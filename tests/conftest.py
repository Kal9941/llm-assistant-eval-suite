from pathlib import Path

import pytest

from assistant.corpus import Section, load_corpus

CORPUS = Path(__file__).parent.parent / "corpus"


@pytest.fixture(scope="session")
def corpus() -> list[Section]:
    return load_corpus(CORPUS)
