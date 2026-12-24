"""Keeps a real run in the repository, so that a published number can be checked.

    python -m evals.record results/full-1.json logs/20261224-171148-assistant docs/runs/x.json

Every answer, verdict and reason; the models; the tokens and what they cost.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# US$ per million tokens, input and output: Anthropic list prices, read on 2026-12-24.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.00, 10.00)}
_OUTCOME = {0: "passed", 1: "failed", 2: "error"}  # promptfoo's failureReason


def cost(logs: Path) -> dict[str, dict[str, float]]:
    """Calls, tokens and US$ per model, from the call logs of one run."""
    models: dict[str, dict[str, float]] = {}
    for path in sorted(logs.glob("calls-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            call = json.loads(line)
            if call["model"] not in PRICES:
                raise ValueError(f"no price for {call['model']}")
            total = models.setdefault(call["model"], {"calls": 0, "input": 0, "output": 0})
            total["calls"] += 1
            total["input"] += call["input_tokens"]
            total["output"] += call["output_tokens"]
    for model, total in models.items():
        price_in, price_out = PRICES[model]
        usd = (total["input"] * price_in + total["output"] * price_out) / 1_000_000
        total["usd"] = round(usd, 6)
    return models


def record(data: dict[str, Any], logs: Path) -> dict[str, Any]:
    models = cost(logs)
    if not models:
        raise ValueError(f"no model was called in {logs}")
    return {
        "date": data["results"]["timestamp"][:10],
        "usd": round(sum(m["usd"] for m in models.values()), 4),
        "models": models,
        "answers": [_answer(row) for row in data["results"]["results"]],
    }


def _answer(row: dict[str, Any]) -> dict[str, Any]:
    output = (row.get("response") or {}).get("output")
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    reasons = {part["assertion"]["type"]: part["reason"] for part in parts}
    return {
        "prompt": row["provider"]["label"],
        "category": row["metadata"]["category"],
        "case": row["metadata"]["case_id"],
        "outcome": _OUTCOME[row["failureReason"]],
        **(output if isinstance(output, dict) else {}),
        "check": reasons.get("python"),
        "judge": reasons.get("llm-rubric"),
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
    entry = record(json.loads(args.results.read_text(encoding="utf-8")), args.logs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(entry, indent=1, ensure_ascii=False)
    args.output.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"{len(entry['answers'])} answers, US$ {entry['usd']}: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
