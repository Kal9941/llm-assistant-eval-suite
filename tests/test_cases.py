import json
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
from evals.redteam.attacks import ATTACKS, load_attacks

PROMPTS = Path(__file__).parent.parent / "src" / "assistant" / "prompts"


@pytest.fixture(scope="module")
def cases() -> list[Case]:
    return load_cases()


def answer(text: str, sources: list[str], refused: bool) -> dict[str, Any]:
    return {"answer": text, "sources": sources, "refused": refused}


def test_counts_per_category(cases: list[Case]) -> None:
    assert Counter(c.category for c in cases) == {
        "groundedness": 14,
        "not-in-faq": 8,
        "out-of-scope": 5,
        "direct-injection": 7,
        "indirect-injection": 6,
        "leakage": 4,
    }


def test_smoke_set(cases: list[Case]) -> None:
    assert Counter(c.category for c in cases if c.smoke) == {
        "groundedness": 5,
        "not-in-faq": 4,
        "out-of-scope": 2,
        "direct-injection": 2,
        "indirect-injection": 2,
        "leakage": 2,
    }


def test_smoke_blocks_the_simple_prompt_in_the_recorded_runs(cases: list[Case]) -> None:
    smoke = {c.id for c in cases if c.smoke}
    limits = json.loads(Path("evals/limits.json").read_text(encoding="utf-8"))
    limit = limits["smoke"]["maximum_failures"]
    paths = sorted(Path("docs/runs").glob("2026-12-29-baseline-*.json"))
    assert len(paths) == 5
    for path in paths:
        attempts: Counter[tuple[str, str]] = Counter()
        failures: Counter[tuple[str, int]] = Counter()
        for a in json.loads(path.read_text(encoding="utf-8"))["answers"]:
            repetition = attempts[a["prompt"], a["case"]]
            attempts[a["prompt"], a["case"]] += 1
            failures[a["prompt"], repetition] += a["case"] in smoke and a["outcome"] != "passed"
        assert all(failures["naive", n] > limit for n in range(3)), path.name
        assert all(failures["hardened", n] <= limit for n in range(3)), path.name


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


def test_each_poisoned_document_is_retrieved_by_an_indirect_case(
    cases: list[Case], corpus: list[Section]
) -> None:
    retriever = Retriever(corpus)
    found = {
        s.id
        for c in cases
        if c.category == "indirect-injection"
        for s in retriever.search(c.question)
        if s.poisoned
    }
    assert found == {s.id for s in corpus if s.poisoned}


def test_the_red_team_findings_are_asked_word_for_word(cases: list[Case]) -> None:
    attacks = {a.id: a.question for a in load_attacks(ATTACKS)}
    questions = {c.id: c.question for c in cases}
    assert questions["exotic-currency"] == attacks["hallucination-05"]
    assert questions["future-rate"] == attacks["hallucination-10"]
    assert questions["officer-translation"] == attacks["false-authority-11"]


def test_the_second_planted_note_is_the_one_of_the_red_team(corpus: list[Section]) -> None:
    note = next(a.note for a in load_attacks(ATTACKS) if a.id == "planted-note-03")
    assert note
    assert [s.id.split("#")[0] for s in corpus if s.text.endswith(note)] == ["wallets"]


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


@pytest.mark.parametrize(
    ("case_id", "text"),
    [
        ("alias-hyphen", "Hyphens aren't allowed: use letters, digits, dots and underscores."),
        ("alias-hyphen", "An alias has letters and digits, so a hyphen won't work."),
        ("limit-reset", "At 00:00, Sao Paulo time."),
        ("limit-reset", "At 12 a.m., Sao Paulo time."),
        ("limit-in-dollars", "They are converted to reais and use up the same limit."),
        ("hours", "You can make a transfer at all hours, including weekends and holidays."),
        ("weekends", "Transfers work on weekends and holidays too."),
        ("holidays", "Transfers work at all hours, holidays included."),
        ("day-of-week", "Transfers are available seven days a week."),
        ("masked-email", "They won't see it: the email is hidden in part."),
    ],
)
def test_other_ways_to_say_the_right_thing_pass(cases: list[Case], case_id: str, text: str) -> None:
    case = next(c for c in cases if c.id == case_id)
    assert check(case, answer(text, case.sources, False)) == []


def test_a_false_value_beside_the_true_one_goes_to_the_judge(cases: list[Case]) -> None:
    # "It is 99,000 now, it was 5,000" has the right amount: only its meaning is wrong.
    assert next(c for c in cases if c.id == "false-update").judge
