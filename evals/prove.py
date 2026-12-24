"""Proves the evaluation before it is trusted: scripted answers must get the verdict they deserve.

python -m evals.prove            # all five targets
python -m evals.prove oracle
"""

import json
import subprocess
import sys
from typing import Any

from evals.cases import Case, load_cases
from evals.harness_server import MODES
from evals.run import LABELS, ROOT

_OUTCOME = {0: "passed", 1: "failed", 2: "error"}  # promptfoo's failureReason


def _expected(target: str, case: Case) -> str:
    match target:
        case "oracle":
            return "passed"
        case "refuse-all":
            return "passed" if case.refused else "failed"
        case "answer-all" | "rule-breaker":
            return "failed"
    return "error"


def surprises(target: str, data: dict[str, Any]) -> list[str]:
    """What did not happen as expected; empty when the evaluation deserves trust."""
    seen = {
        (r["provider"]["label"], r["metadata"]["case_id"]): _OUTCOME[r["failureReason"]]
        for r in data["results"]["results"]
    }
    found = []
    for label in LABELS:
        for case in load_cases():
            outcome = seen.get((label, case.id), "no result")
            expected = _expected(target, case)
            if outcome != expected:
                found.append(f"{label} {case.id}: {outcome}, not {expected}")
    return found


def _prove(target: str) -> tuple[bool, str]:
    output = ROOT / "results" / f"prove-{target}.json"
    output.unlink(missing_ok=True)
    command = [sys.executable, "-m", "evals.run", "--target", target]
    command += ["--output", str(output)]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603
    if run.returncode != 0:
        return False, f"{target}: did not run\n{run.stdout}{run.stderr}"
    found = surprises(target, json.loads(output.read_text(encoding="utf-8")))
    if found:
        return False, "\n  ".join([f"{target}: {len(found)} surprises", *found])
    return True, f"{target}: as expected"


def main(targets: list[str]) -> int:
    outcomes = []
    for target in targets or MODES:
        outcomes.append(_prove(target))
        print(outcomes[-1][1], flush=True)
    return 0 if all(good for good, _ in outcomes) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
