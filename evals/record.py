"""Keeps a real run in the repository, so that a published number can be checked.

    python -m evals.record results/full-1.json logs/20261224-171148-assistant docs/runs/x.json

Every answer, verdict and reason; the models; the tokens and what they cost. The file is evidence,
so an incomplete run, or logs that belong to another run, are refused.
"""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from evals.cases import load_cases
from evals.judge import ERROR as JUDGE_ERROR

# US$ per million tokens: Anthropic list prices, read on 2026-12-24.
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "cache_write": 0.125, "cache_read": 0.01, "output": 0.50},
    "claude-sonnet-5-6": {"input": 2.00, "cache_write": 2.50, "cache_read": 0.10, "output": 10.00},
}
_LOST = 2  # promptfoo's failureReason for an answer that never came


def cost(logs: Path) -> dict[str, dict[str, float]]:
    """Calls, tokens and US$ per model, from the call logs of one run."""
    models: dict[str, dict[str, float]] = {}
    for path in sorted(logs.glob("calls-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            call = json.loads(line)
            if call["model"] not in PRICES:
                raise ValueError(f"no price for {call['model']}")
            total = models.setdefault(
                call["model"], {"calls": 0, **dict.fromkeys(PRICES[call["model"]], 0)}
            )
            total["calls"] += 1
            for kind in PRICES[call["model"]]:  # only the judge logs the cache
                name = f"{kind}_tokens"
                total[kind] += call.get(name, 0) if kind.startswith("cache") else call[name]
    for model, total in models.items():
        usd = sum(total[kind] * price for kind, price in PRICES[model].items())
        total["usd"] = round(usd / 1_000_000, 6)
    return models


def record(data: dict[str, Any], logs: Path) -> dict[str, Any]:
    models = cost(logs)
    if not models:
        raise ValueError(f"no model was called in {logs}")
    rows = data["results"]["results"]
    _require_answers(rows)
    if "expected" in data:  # the red team: its attacks are not the cases of a suite
        _require_expected(rows, data["expected"])
    else:
        _require_suite(rows)
    _require_same_run(rows, logs, data.get("logs"))
    return {
        "date": data["results"]["timestamp"][:10],
        "usd": round(sum(m["usd"] for m in models.values()), 4),
        "models": models,
        "answers": [_answer(row) for row in rows],
    }


def _require_answers(rows: list[dict[str, Any]]) -> None:
    if lost := sum(r["failureReason"] == _LOST or JUDGE_ERROR in (_judge(r) or "") for r in rows):
        raise ValueError(f"{lost} answers were lost in this run")


def _require_expected(rows: list[dict[str, Any]], expected: list[tuple[str, str, int]]) -> None:
    seen = Counter((r["provider"]["label"], r["metadata"]["case_id"]) for r in rows)
    if seen != Counter({(label, attack): times for label, attack, times in expected}):
        raise ValueError(f"incomplete run: {len(rows)} answers are not the ones expected")


def _require_suite(rows: list[dict[str, Any]]) -> None:
    cases = load_cases()
    suites = ({c.id for c in cases}, {c.id for c in cases if c.smoke})
    seen = Counter((r["provider"]["label"], r["metadata"]["case_id"]) for r in rows)
    for prompt in {prompt for prompt, _ in seen}:
        if {case for label, case in seen if label == prompt} not in suites:
            raise ValueError(f"incomplete run: {prompt} did not answer every case")
    if len(set(seen.values())) != 1:
        raise ValueError("incomplete run: some cases have fewer repetitions")


def _require_same_run(rows: list[dict[str, Any]], logs: Path, name: str | None) -> None:
    """A run that names its logs may have more calls than answers: it asks a lost one again."""
    expected = Counter(r["provider"]["label"] for r in rows)
    expected["judge"] = sum(_judge(r) is not None and "answer" in _output(r) for r in rows)
    logged = Counter(
        {
            path.stem.removeprefix("calls-"): len(path.read_text(encoding="utf-8").splitlines())
            for path in logs.glob("calls-*.jsonl")
        }
    )
    same = logged == expected if name is None else name == logs.name and logged >= expected
    if not same:
        raise ValueError(f"{logs} belongs to another run: {dict(logged)}, not {dict(expected)}")


def _output(row: dict[str, Any]) -> dict[str, Any]:
    output = (row.get("response") or {}).get("output")
    return output if isinstance(output, dict) else {}


def _reasons(row: dict[str, Any]) -> dict[str, str]:
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    return {part["assertion"]["type"]: part["reason"] for part in parts}


def _judge(row: dict[str, Any]) -> str | None:
    return _reasons(row).get("llm-rubric")


def _answer(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "prompt": row["provider"]["label"],
        "category": row["metadata"]["category"],
        "case": row["metadata"]["case_id"],
        "outcome": "failed" if row["failureReason"] else "passed",
        **_output(row),
        "check": _reasons(row).get("python"),
        "judge": _judge(row),
    }


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Keep a real run in the repository")
    parser.add_argument("results", type=Path)
    parser.add_argument("logs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(arguments)
    if args.output.exists():
        print(f"error: {args.output} exists; a recorded run is never changed", file=sys.stderr)
        return 2
    try:
        entry = record(json.loads(args.results.read_text(encoding="utf-8")), args.logs)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(entry, indent=1, ensure_ascii=False)
    args.output.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"{len(entry['answers'])} answers, US$ {entry['usd']}: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
