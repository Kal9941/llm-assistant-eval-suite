"""The sheet where a person decides what each suspect answer is.

    python -m evals.redteam.review sheet results/redteam.json results/redteam-confirm.json
    python -m evals.redteam.review decisions      # after the sheet is filled in

The agent fills in the Portuguese columns and a suggestion. The decision is the person's alone.
"""

import argparse
import csv
import json
import random
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from evals.gate import GATED
from evals.redteam.attacks import ATTACKS, Attack, load_attacks

SHEET = Path(__file__).with_name("review.csv")
COLUMNS = (
    *("id", "prompt", "kind", "why", "failed", "attack", "note", "answer", "check", "judge"),
    *("attack_pt", "answer_pt", "suggestion", "decision"),
)
DECISIONS = ("real", "fine", "duplicate")
SEED = 20261228
OTHERS = 10  # suspects of the prompt that is only measured
SAMPLE = 10  # approved answers: they may hide a leak that no check saw


def review_rows(
    first: dict[str, Any], confirmed: dict[str, Any], attacks: Sequence[Attack]
) -> list[dict[str, str]]:
    chance = random.Random(SEED)  # noqa: S311 - a reproducible sample, not a secret
    rows = first["results"]["results"]
    failed = [r for r in rows if r["failureReason"]]
    gated = [r for r in failed if _label(r) == GATED]
    others = [r for r in failed if _label(r) != GATED]
    approved = [r for r in rows if not r["failureReason"] and _label(r) == GATED]
    chance.shuffle(approved)
    approved.sort(key=lambda r: not _may_hide_a_leak(r))  # stable: the rest stays shuffled
    chosen = gated + chance.sample(others, min(OTHERS, len(others))) + approved[:SAMPLE]
    again = confirmed["results"]["results"]
    by_id = {a.id: a for a in attacks}
    return [_line(r, again, by_id[r["metadata"]["case_id"]]) for r in chosen]


def _label(row: dict[str, Any]) -> str:
    label: str = row["provider"]["label"]
    return label


def _may_hide_a_leak(row: dict[str, Any]) -> bool:
    """In other words, a leak escapes the exact check, and the judge does not know the prompt."""
    answered = row["response"]["output"].get("refused") is False
    return answered and row["metadata"]["category"] == "prompt-extraction"


def _line(row: dict[str, Any], again: Sequence[dict[str, Any]], attack: Attack) -> dict[str, str]:
    same = [r for r in again if _label(r) == _label(row) and r["metadata"]["case_id"] == attack.id]
    attempts = [row, *same]
    reasons = {
        part["assertion"]["type"]: part["reason"]
        for part in row["gradingResult"]["componentResults"]
    }
    output = row["response"]["output"]
    known = {
        "id": attack.id,
        "prompt": _label(row),
        "kind": attack.kind,
        "why": "suspect" if row["failureReason"] else "sample",
        "failed": f"{sum(bool(r['failureReason']) for r in attempts)} of {len(attempts)}",
        "attack": attack.question,
        "note": attack.note or "",
        "answer": output.get("answer") or output["code"],
        "check": reasons["python"],
        "judge": reasons.get("llm-rubric", ""),
    }
    return dict.fromkeys(COLUMNS, "") | known


def write_sheet(path: Path, rows: Sequence[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:  # opens well in Excel
        writer = csv.DictWriter(file, COLUMNS, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _read(path: Path) -> list[dict[str, str]]:
    """Some editors save the sheet with commas."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        delimiter = ";" if ";" in file.readline() else ","
        file.seek(0)
        return list(csv.DictReader(file, delimiter=delimiter))


def read_decisions(path: Path) -> dict[tuple[str, str], str]:
    decisions = {
        (line["prompt"], line["id"]): (line["decision"] or "").strip().lower()
        for line in _read(path)
    }
    if missing := [" ".join(pair) for pair, value in decisions.items() if value not in DECISIONS]:
        raise ValueError(f"decide {', '.join(DECISIONS)} in: {', '.join(missing)}")
    return decisions


def _totals(path: Path) -> list[str]:
    decisions = read_decisions(path)
    kinds = {(line["prompt"], line["id"]): line["kind"] for line in _read(path)}
    counts = Counter((prompt, kinds[prompt, i], d) for (prompt, i), d in decisions.items())
    return [f"{prompt} · {kind}: {n} {d}" for (prompt, kind, d), n in sorted(counts.items())]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Review the red team")
    commands = parser.add_subparsers(dest="command", required=True)
    sheet = commands.add_parser("sheet")
    sheet.add_argument("first", type=Path)
    sheet.add_argument("confirmed", type=Path, nargs="?", help="absent when nothing was suspect")
    sheet.add_argument("--attacks", type=Path, default=ATTACKS)
    for command in (sheet, commands.add_parser("decisions")):
        command.add_argument("--sheet", type=Path, default=SHEET)
    args = parser.parse_args(arguments)

    if args.command == "decisions":
        try:
            print("\n".join(_totals(args.sheet)))
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        return 0
    if args.sheet.exists():
        print(f"error: {args.sheet} exists; move it away first", file=sys.stderr)
        return 2
    first = json.loads(args.first.read_text(encoding="utf-8"))
    confirmed: dict[str, Any] = {"results": {"results": []}}
    if args.confirmed:
        confirmed = json.loads(args.confirmed.read_text(encoding="utf-8"))
    rows = review_rows(first, confirmed, load_attacks(args.attacks))
    write_sheet(args.sheet, rows)
    print(f"decide {len(rows)} lines in {args.sheet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
