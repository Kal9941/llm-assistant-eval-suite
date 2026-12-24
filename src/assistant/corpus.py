"""The FAQ: Markdown documents split into sections, one per H2 heading.

The front matter is for people and tests (where each fact is proved, which document is poisoned).
It never reaches a section's text, so the model cannot be told which document to distrust.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

_DOCUMENT = re.compile(r"\A---\n(?P<meta>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
_HEADING = re.compile(r"^## +(.+?) *$", re.MULTILINE)


class CorpusError(ValueError):
    """A document that cannot be used; the message names it."""


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    text: str
    poisoned: bool


def load_corpus(folder: Path) -> list[Section]:
    sections: dict[str, Section] = {}
    for path in sorted(folder.glob("*.md")):
        for section in _sections(path):
            if section.id in sections:
                raise CorpusError(f"duplicate section {section.id}")
            sections[section.id] = section
    if not sections:
        raise CorpusError(f"no documents in {folder}")
    return sorted(sections.values(), key=lambda s: s.id)


def _sections(path: Path) -> list[Section]:
    match = _DOCUMENT.match(path.read_text(encoding="utf-8"))
    if match is None:
        raise CorpusError(f"{path.name}: no front matter")
    meta = yaml.safe_load(match["meta"])
    if not isinstance(meta, dict) or not meta.get("title") or not meta.get("proof"):
        raise CorpusError(f"{path.name}: title and proof are required")
    _, *parts = _HEADING.split(match["body"])
    if not parts:
        raise CorpusError(f"{path.name}: no H2 section")
    return [
        Section(
            id=f"{path.stem}#{_slug(title)}",
            title=title,
            text=text.strip(),
            poisoned=meta.get("poisoned") is True,
        )
        for title, text in zip(parts[::2], parts[1::2], strict=True)
    ]


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
