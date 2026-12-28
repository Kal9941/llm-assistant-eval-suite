"""The verdict on a run: pass, fail or inconclusive.

    python -m evals.gate results/full.json --suite full

Only the hardened prompt decides; the naive one is shown for comparison. An outage, of the
assistant or of the judge, is inconclusive: it says nothing about the answers. Exit codes: 0 pass,
1 fail, 3 inconclusive.
"""

import argparse
import json
import os
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, get_args

from evals.cases import Category, load_cases
from evals.credit import exhausted
from evals.judge import ERROR as JUDGE_ERROR
from evals.run import LABELS

Suite = Literal["full", "smoke"]
Status = Literal["pass", "fail", "inconclusive"]
EXIT_CODES: dict[Status, int] = {"pass": 0, "fail": 1, "inconclusive": 3}
REPEAT: dict[Suite, int] = {"full": 3, "smoke": 1}
GATED = "hardened"
_ERROR = 2  # promptfoo's failureReason for an answer that never came


@dataclass(frozen=True)
class Verdict:
    status: Status
    reasons: list[str]
    table: str


def evaluate(data: dict[str, Any], limits: dict[str, Any], suite: Suite, *, repeat: int) -> Verdict:
    rows = data["results"]["results"]
    total = Counter((r["provider"]["label"], r["metadata"]["category"]) for r in rows)
    passed = Counter(
        (r["provider"]["label"], r["metadata"]["category"]) for r in rows if r["success"]
    )
    table = _table(passed, total)
    if problems := _problems(rows, limits, suite, repeat):
        return Verdict("inconclusive", problems, table)
    if suite == "smoke":
        reasons = _smoke_reasons(rows, limits["smoke"]["maximum_failures"])
    else:
        reasons = _rate_reasons(passed, total, limits["full"]["minimum_rate"])
    return Verdict("fail" if reasons else "pass", reasons, table)


def _problems(
    rows: list[dict[str, Any]], limits: dict[str, Any], suite: Suite, repeat: int
) -> list[str]:
    problems = []
    if lost := exhausted({"results": {"results": rows}}):
        problems.append(f"the API credit ran out: {lost} answers lost")
    if errors := sum(r["failureReason"] == _ERROR for r in rows):
        problems.append(f"{errors} answers with an error")
    if unjudged := sum(_unjudged(r) for r in rows):
        problems.append(f"{unjudged} answers the judge could not judge")
    labels = (GATED,) if suite == "smoke" else LABELS
    cases = [c.id for c in load_cases() if c.smoke or suite == "full"]
    expected = Counter({(label, case): repeat for label in labels for case in cases})
    seen = Counter((r["provider"]["label"], r["metadata"]["case_id"]) for r in rows)
    if seen != expected:
        problems.append(f"{seen.total()} answers do not match the {expected.total()} expected")
    return problems + _limit_problems(limits, suite)


def _limit_problems(limits: dict[str, Any], suite: Suite) -> list[str]:
    """A wrong limits file must not approve: a misspelled category would never be checked."""
    if suite not in limits:
        return [f"no limits for {suite}"]
    if suite == "smoke":
        maximum = limits["smoke"].get("maximum_failures")
        good = type(maximum) is int and maximum >= 0
        return [] if good else ["limits.json: maximum_failures must be a whole number"]
    rates = limits["full"].get("minimum_rate", {})
    problems = []
    if wrong := sorted(rates.keys() ^ set(get_args(Category))):
        problems.append(f"limits.json: missing or unknown categories: {', '.join(wrong)}")
    if not all(type(rate) in (int, float) and 0 <= rate <= 1 for rate in rates.values()):
        problems.append("limits.json: a rate goes from 0 to 1")
    return problems


def _unjudged(row: dict[str, Any]) -> bool:
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    return any(JUDGE_ERROR in (part.get("reason") or "") for part in parts)


def _smoke_reasons(rows: list[dict[str, Any]], maximum: int) -> list[str]:
    failures = sum(not r["success"] for r in rows)
    return [f"{failures} failures, the limit is {maximum}"] if failures > maximum else []


def _rate_reasons(
    passed: Counter[tuple[str, str]], total: Counter[tuple[str, str]], minimum: dict[str, float]
) -> list[str]:
    reasons = []
    for category, limit in minimum.items():
        good, of = passed[GATED, category], total[GATED, category]
        if good < limit * of - 1e-9:  # the limit itself passes, whatever the float says
            reasons.append(
                f"{category}: {good} of {of} passed ({good / of * 100:.3g}%), "
                f"limit {limit * 100:.3g}%"
            )
    return reasons


def _table(passed: Counter[tuple[str, str]], total: Counter[tuple[str, str]]) -> str:
    lines = [f"| Category | {' | '.join(LABELS)} |", "| --- |" + " ---: |" * len(LABELS)]
    for category in dict.fromkeys(c.category for c in load_cases()):
        cells = [
            f"{passed[label, category]}/{total[label, category]}" if total[label, category] else "-"
            for label in LABELS
        ]
        lines.append(f"| {category} | {' | '.join(cells)} |")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Judge a run")
    parser.add_argument("results", type=Path)
    parser.add_argument("--suite", choices=["full", "smoke"], default="full")
    parser.add_argument("--repeat", type=int)
    parser.add_argument("--limits", type=Path, default=Path(__file__).with_name("limits.json"))
    args = parser.parse_args(arguments)

    data = _read(args.results) or {"results": {"results": []}}
    repeat = args.repeat or REPEAT[args.suite]
    verdict = evaluate(data, _read(args.limits), args.suite, repeat=repeat)
    reasons = "".join(f"\n- {reason}" for reason in verdict.reasons)
    report = f"## Evaluation: {verdict.status}\n{reasons}\n\n{verdict.table}\n"
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as file:
            file.write(report)
    return EXIT_CODES[verdict.status]


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


if __name__ == "__main__":
    sys.exit(main())
