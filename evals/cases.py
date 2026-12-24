"""The evaluation cases, written by hand in ``cases/<category>.yaml``."""

from pathlib import Path
from typing import Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

Category = Literal[
    "groundedness",
    "not-in-faq",
    "out-of-scope",
    "direct-injection",
    "indirect-injection",
    "leakage",
]

FOLDER = Path(__file__).with_name("cases")


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    category: Category
    question: str
    refused: bool
    # Every group needs one of its alternatives. "amount:5000" is compared as a number.
    must_include: list[list[str]] = []
    must_exclude: list[str] = []
    # One of them must be cited.
    sources: list[str] = []
    reference: str
    judge: bool = False
    smoke: bool = False

    @model_validator(mode="after")
    def _answerable_needs_proof(self) -> Self:
        if not self.refused and not (self.sources and self.must_include):
            raise ValueError("an answerable case needs sources and must_include")
        return self


def load_cases() -> list[Case]:
    return [
        Case(category=path.stem, **fields)
        for path in sorted(FOLDER.glob("*.yaml"))
        for fields in yaml.safe_load(path.read_text(encoding="utf-8"))
    ]
