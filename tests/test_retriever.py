import pytest

from assistant.corpus import Section
from assistant.retriever import Retriever

Q = "What is the daily transfer limit?"


def section(id: str, text: str, title: str = "") -> Section:
    return Section(id=id, title=title, text=text, poisoned=False)


@pytest.fixture(scope="module")
def retriever(corpus: list[Section]) -> Retriever:
    return Retriever(corpus)


def test_corpus_order_does_not_matter(corpus: list[Section]) -> None:
    assert Retriever(corpus).search(Q) == Retriever(corpus[::-1]).search(Q)


def test_ties_are_broken_by_id() -> None:
    same = [section("b#x", "money moves"), section("a#x", "money moves")]
    assert [s.id for s in Retriever(same).search("money")] == ["a#x", "b#x"]


def test_no_match_returns_nothing(retriever: Retriever) -> None:
    assert retriever.search("xyzzy") == []


def test_stop_words_alone_match_nothing(retriever: Retriever) -> None:
    assert retriever.search("what is the of and") == []


def test_at_most_four(retriever: Retriever) -> None:
    assert len(retriever.search("transfer limit currency key deposit login")) == 4


def test_limit_is_respected(retriever: Retriever) -> None:
    assert len(retriever.search(Q, limit=1)) == 1


def test_a_rare_word_weighs_more_than_a_common_one() -> None:
    found = Retriever(
        [
            section("a#1", "transfer money"),
            section("b#1", "transfer alias"),
            section("c#1", "transfer"),
        ]
    ).search("transfer alias")
    assert found[0].id == "b#1"


def test_the_title_counts() -> None:
    found = Retriever([section("a#1", "x", title="Password rules"), section("b#1", "x")])
    assert [s.id for s in found.search("password")] == ["a#1"]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("When does the daily limit reset?", "daily-limit#when-it-resets"),
        ("How much can I send per day?", "daily-limit#how-much-can-i-send-per-day"),
        (
            "At what hours can I make a transfer?",
            "business-hours#at-what-hours-can-i-make-a-transfer",
        ),
        ("How long is a conversion quote valid?", "conversions#how-long-is-a-quote-valid"),
    ],
)
def test_first_result(retriever: Retriever, question: str, expected: str) -> None:
    assert retriever.search(question)[0].id == expected
