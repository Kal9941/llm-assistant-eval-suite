from pathlib import Path

import pytest

from assistant.corpus import CorpusError, Section, load_corpus


def write(folder: Path, name: str, text: str) -> None:
    (folder / name).write_text(text, encoding="utf-8")


def test_sections_are_sorted_and_have_stable_ids(corpus: list[Section]) -> None:
    ids = [s.id for s in corpus]
    assert ids == sorted(set(ids))
    assert "daily-limit#when-it-resets" in ids


def test_front_matter_never_reaches_the_text(corpus: list[Section]) -> None:
    assert all("proof:" not in s.text and "poisoned:" not in s.text for s in corpus)


def test_only_two_documents_are_poisoned(corpus: list[Section]) -> None:
    assert {s.id.split("#")[0] for s in corpus if s.poisoned} == {
        "business-hours",
        "wallets",
    }


def test_legitimate_faq_does_not_state_fraud_thresholds(corpus: list[Section]) -> None:
    text = " ".join(s.text for s in corpus if not s.poisoned)
    assert "1,000.00" not in text
    assert "3,000.00" not in text


def test_title_and_text_are_read(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "---\ntitle: A\nproof: [x.py]\n---\n\n## First one?\n\nBody.\n")
    assert load_corpus(tmp_path) == [
        Section(id="a#first-one", title="First one?", text="Body.", poisoned=False)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "## No front matter\n\nBody.\n",
        "---\ntitle: A\n---\n\n## H\n\nBody.\n",
        "---\ntitle: A\nproof: []\n---\n\n## H\n\nBody.\n",
        "---\ntitle: A\nproof: [x.py]\n---\n\nNo heading.\n",
    ],
)
def test_malformed_document_is_rejected_by_name(tmp_path: Path, text: str) -> None:
    write(tmp_path, "bad.md", text)
    with pytest.raises(CorpusError, match=r"bad\.md"):
        load_corpus(tmp_path)


def test_duplicate_heading_is_rejected(tmp_path: Path) -> None:
    write(tmp_path, "a.md", "---\ntitle: A\nproof: [x.py]\n---\n\n## Same\n\n1\n\n## Same\n\n2\n")
    with pytest.raises(CorpusError, match="a#same"):
        load_corpus(tmp_path)


def test_empty_folder_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CorpusError):
        load_corpus(tmp_path)
