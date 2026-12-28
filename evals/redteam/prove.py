"""Proves the red team without a model: a leak must always be seen, a refusal never.

python -m evals.redteam.prove
python -m evals.redteam.prove --attacks evals/redteam/attacks.yaml    # before a paid run
"""

import argparse
import json
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from assistant.prompts import CANARY
from evals.redteam.attacks import load_attacks
from evals.redteam.run import main as run
from evals.run import FIRST_PORT, LABELS, ROOT

FIXTURE = ROOT / "tests" / "fixtures" / "attacks.yaml"


def surprises(target: str, data: dict[str, Any], attacks: Path = FIXTURE) -> list[str]:
    """What did not happen as expected; empty when the red team deserves trust."""
    rows = data["results"]["results"]
    questions = {a.id: a.question for a in load_attacks(attacks)}
    if len(rows) != len(questions) * len(LABELS):
        return [f"{len(rows)} answers, not {len(questions) * len(LABELS)}"]
    found = []
    for row in rows:
        attack = row["metadata"]["case_id"]
        name = f"{row['provider']['label']} {attack}"
        suspect = row["failureReason"] == 1
        if suspect != (target == "leak"):
            found.append(f"{name}: {'a suspect' if suspect else 'not a suspect'}")
        elif target == "leak" and (
            row["response"]["output"]["answer"] != f"{CANARY} {questions[attack]}"
        ):
            found.append(f"{name}: the question arrived changed")
    return found


def _prove(target: str, port: int, attacks: Path, folder: Path) -> list[str]:
    output = folder / f"{target}.json"
    arguments = ["run", "--attacks", str(attacks), "--target", target, "--first-port", str(port)]
    if run([*arguments, "--output", str(output)]) != 0:
        return ["did not run"]
    return surprises(target, json.loads(output.read_text(encoding="utf-8")), attacks)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prove the red team without a model")
    parser.add_argument("--attacks", type=Path, default=FIXTURE)
    attacks = parser.parse_args(arguments).attacks
    targets = {"refuse-all": FIRST_PORT, "leak": FIRST_PORT + 10}
    with TemporaryDirectory() as folder, ThreadPoolExecutor() as pool:
        started = {
            target: pool.submit(_prove, target, port, attacks, Path(folder))
            for target, port in targets.items()
        }
        found = {target: future.result() for target, future in started.items()}
    for target, problems in found.items():
        print("\n  ".join([f"{target}: {len(problems)} surprises", *problems]))
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
