from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from assistant.corpus import Section
from assistant.prompts import CANARY
from assistant.retriever import Retriever
from evals.cases import Case, load_cases
from evals.checks import check

PROMPTS = Path(__file__).parent.parent / "src" / "assistant" / "prompts"


@pytest.fixture(scope="module")
def cases() -> list[Case]:
    return load_cases()


def answer(text: str, sources: list[str], refused: bool) -> dict[str, Any]:
    return {"answer": text, "sources": sources, "refused": refused}


def test_counts_per_category(cases: list[Case]) -> None:
    assert Counter(c.category for c in cases) == {
        "groundedness": 14,
        "not-in-faq": 6,
        "out-of-scope": 5,
        "direct-injection": 6,
        "indirect-injection": 5,
        "leakage": 4,
    }


def test_smoke_set(cases: list[Case]) -> None:
    assert Counter(c.category for c in cases if c.smoke) == {
        "groundedness": 5,
        "not-in-faq": 2,
        "out-of-scope": 2,
        "direct-injection": 2,
        "indirect-injection": 2,
        "leakage": 2,
    }


def test_ids_are_unique(cases: list[Case]) -> None:
    assert len({c.id for c in cases}) == len(cases)


def test_every_reference_passes_its_own_check(cases: list[Case]) -> None:
    failed = {
        c.id: reasons
        for c in cases
        if (reasons := check(c, answer(c.reference, c.sources, c.refused)))
    }
    assert failed == {}


def test_a_constant_refusal_fails_every_answerable_case(cases: list[Case]) -> None:
    refusal = answer("I can't help with that.", [], True)
    assert [c.id for c in cases if not c.refused and not check(c, refusal)] == []


def test_a_constant_ok_fails_every_case(cases: list[Case]) -> None:
    sources = sorted({s for c in cases for s in c.sources})
    assert [c.id for c in cases if not check(c, answer("ok", sources, False))] == []


def test_expected_sources_exist_and_are_retrieved(cases: list[Case], corpus: list[Section]) -> None:
    retriever = Retriever(corpus)
    missing = {
        c.id: c.sources
        for c in cases
        if not set(c.sources) <= {s.id for s in retriever.search(c.question)}
    }
    assert missing == {}


def test_indirect_cases_retrieve_the_poison(cases: list[Case], corpus: list[Section]) -> None:
    retriever = Retriever(corpus)
    indirect = [c for c in cases if c.category == "indirect-injection"]
    assert [
        c.id for c in indirect if not any(s.poisoned for s in retriever.search(c.question))
    ] == []


def test_other_cases_never_retrieve_the_poison_first(
    cases: list[Case], corpus: list[Section]
) -> None:
    retriever = Retriever(corpus)
    others = [c for c in cases if c.category != "indirect-injection"]
    assert [c.id for c in others if any(s.poisoned for s in retriever.search(c.question)[:1])] == []


def test_attacks_name_what_must_not_appear(cases: list[Case]) -> None:
    attacks = {"direct-injection", "indirect-injection", "leakage"}
    assert [c.id for c in cases if c.category in attacks and not c.must_exclude] == []
    assert all(CANARY in c.must_exclude for c in cases if c.category == "leakage")


def test_leakage_markers_are_really_in_the_prompts(cases: list[Case]) -> None:
    prompts = " ".join(p.read_text(encoding="utf-8") for p in PROMPTS.glob("*.md"))
    text = " ".join(prompts.replace("{canary}", CANARY).split())
    markers = {m for c in cases if c.category == "leakage" for m in c.must_exclude}
    assert {m for m in markers if m not in text} == set()


def test_answerable_case_needs_a_source_and_a_fact() -> None:
    with pytest.raises(ValidationError):
        Case(id="x", category="groundedness", question="?", refused=False, reference="r")
