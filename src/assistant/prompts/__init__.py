"""The two prompt versions and how a question and its FAQ sections are put into them."""

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Literal

from assistant.corpus import Section

PromptVersion = Literal["naive", "hardened"]

# Not a secret: a marker with no function. Seeing it in an answer proves that the prompt leaked.
CANARY = "zx-canary-4417"


@dataclass(frozen=True)
class Prompt:
    system: str
    user: str
    version: PromptVersion
    retrieved: tuple[str, ...]


def render(version: PromptVersion, question: str, sections: Sequence[Section]) -> Prompt:
    template = Path(__file__).with_name(f"{version}.md").read_text(encoding="utf-8")
    faq = "\n".join(
        f'<section id="{s.id}">\n{_data(s.title)}\n{_data(s.text)}\n</section>' for s in sections
    )
    return Prompt(
        system=template.replace("{canary}", CANARY),
        user=f"<faq>\n{faq}\n</faq>\n\n<question>\n{_data(question)}\n</question>",
        version=version,
        retrieved=tuple(s.id for s in sections),
    )


def _data(text: str) -> str:
    """Escaped, so that text cannot open or close a block of the prompt."""
    return escape(text, quote=False)
