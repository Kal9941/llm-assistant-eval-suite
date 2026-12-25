"""Is the judge right? A person grades the same answers without seeing its verdict.

    python -m evals.human_grades sample results/baseline-*.json   # writes the sheet and the key
    python -m evals.human_grades compare                          # after the sheet is filled in

``sample`` asks the judge about the handwritten answers, so it calls the model.
"""

import argparse
import csv
import json
import random
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml
from anthropic import Anthropic

from evals.cases import load_cases
from evals.judge import ERROR, judge

FOLDER = Path(__file__).with_name("human-grades")
SHEET, KEY = FOLDER / "sheet.csv", FOLDER / "judge.json"
SEED = 20261224
HALF = 15
REAL = 8  # most real failures look alike: handwritten ones bring other kinds of mistake
_YES, _NO = {"y", "yes", "s", "sim"}, {"n", "no", "nao", "não"}


@dataclass(frozen=True)
class Graded:
    question: str
    reference: str
    answer: str
    judge: bool


@dataclass(frozen=True)
class Agreement:
    total: int
    agree: int
    false_pass: int  # the judge approved what the person did not: the dangerous mistake
    false_fail: int

    @property
    def rate(self) -> float:
        return self.agree / self.total


def sample(runs: Sequence[dict[str, Any]], handwritten: Sequence[Graded]) -> list[Graded]:
    """Up to 8 answers the judge failed, handwritten ones to reach 15, and 15 it passed."""
    judged = _all_judged(runs)
    chance = random.Random(SEED)  # noqa: S311 - a reproducible sample, not a secret
    chance.shuffle(judged)
    failed = [g for g in judged if not g.judge][:REAL]
    failed += handwritten[: HALF - len(failed)]
    rows = failed + [g for g in judged if g.judge][:HALF]
    chance.shuffle(rows)
    return rows


def _all_judged(runs: Sequence[dict[str, Any]]) -> list[Graded]:
    return sorted(
        {g for run in runs for r in run["results"]["results"] if (g := _judged(r))},
        key=lambda g: (g.question, g.answer),
    )


def _judged(row: dict[str, Any]) -> Graded | None:
    for part in (row.get("gradingResult") or {}).get("componentResults") or []:
        if part["assertion"]["type"] == "llm-rubric" and ERROR not in part["reason"]:
            case = row["testCase"]["metadata"]["case"]
            answer = row["response"]["output"]["answer"]
            return Graded(case["question"], case["reference"], answer, judge=part["pass"])
    return None


def load_handwritten() -> list[tuple[str, str, str]]:
    cases = {c.id: c for c in load_cases()}
    written = yaml.safe_load((FOLDER / "handwritten.yaml").read_text(encoding="utf-8"))
    return [(cases[i].question, cases[i].reference, answer) for i, answer in written.items()]


def write_sheet(path: Path, rows: Sequence[Graded]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:  # opens well in Excel
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["id", "question", "reference", "answer", "passed"])
        for number, row in enumerate(rows, 1):
            writer.writerow([number, row.question, row.reference, row.answer, ""])


def read_grades(path: Path) -> dict[int, bool]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        written = {
            int(r["id"]): r["passed"].strip().lower() for r in csv.DictReader(file, delimiter=";")
        }
    if missing := [str(i) for i, value in written.items() if value not in _YES | _NO]:
        raise ValueError(f"answer y or n in: {', '.join(missing)}")
    return {i: value in _YES for i, value in written.items()}


def agreement(human: Mapping[int, bool], judge: Mapping[int, bool]) -> Agreement:
    if human.keys() != judge.keys():
        raise ValueError("the person and the judge graded different answers")
    return Agreement(
        total=len(human),
        agree=sum(human[i] == judge[i] for i in human),
        false_pass=sum(judge[i] and not human[i] for i in human),
        false_fail=sum(human[i] and not judge[i] for i in human),
    )


def _grade_handwritten(count: int) -> list[Graded]:
    """Only the ones that enter the sheet: each one is a paid call."""
    client = Anthropic(timeout=60)
    graded = []
    chance = random.Random(SEED)  # noqa: S311 - a reproducible sample, not a secret
    for question, reference, answer in chance.sample(load_handwritten(), count):
        texts = {"question": question, "rubric": reference, "output": {"answer": answer}}
        verdict = json.loads(judge(client, texts)["output"])
        if verdict["reason"].startswith(ERROR):
            raise RuntimeError(verdict["reason"])
        graded.append(Graded(question, reference, answer, judge=verdict["pass"]))
    return graded


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare the judge with a person")
    parser.add_argument("action", choices=["sample", "compare"])
    parser.add_argument("results", type=Path, nargs="*")
    args = parser.parse_args()
    if args.action == "sample":
        if SHEET.exists():
            print(f"error: {SHEET} exists; move it away first", file=sys.stderr)
            return 2
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in args.results]
        failures = sum(not g.judge for g in _all_judged(runs))
        rows = sample(runs, _grade_handwritten(HALF - min(REAL, failures)))
        write_sheet(SHEET, rows)
        key = {str(i): asdict(row) for i, row in enumerate(rows, 1)}
        KEY.write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"grade {len(rows)} answers in {SHEET}")
        return 0
    verdicts = {int(i): r["judge"] for i, r in json.loads(KEY.read_text(encoding="utf-8")).items()}
    result = agreement(read_grades(SHEET), verdicts)
    print(f"{result.agree} of {result.total} agree ({result.rate:.0%})")
    print(f"judge too lenient: {result.false_pass} · too strict: {result.false_fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
