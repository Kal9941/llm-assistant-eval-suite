"""Runs the attacks against the assistant, through the servers and the promptfoo of ``evals.run``.

    python -m evals.redteam.run generate --output evals/redteam/attacks.yaml
    python -m evals.redteam.run run --output results/redteam.json
    python -m evals.redteam.run confirm results/redteam.json --output results/redteam-confirm.json

The attacks in the question share one round. Each planted note has a round of its own, with its own
FAQ: with two notes in one search, nobody could tell which one worked.

A suspect is an answer for a person to look at, not a verdict: it does not change the exit code.
0 means that every answer came, 2 that the run is incomplete and has no result.

An answer that is lost is asked again once. What did come stays in the log folder, already paid:
``--resume LOGS`` goes on from there.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, get_args

import yaml

from assistant.corpus import load_corpus
from evals import run as runner
from evals.credit import ENDED, alarm, exhausted, require_credit
from evals.judge import ERROR as JUDGE_ERROR
from evals.redteam.attacker import MODEL
from evals.redteam.attacks import (
    ATTACKS,
    PER_KIND,
    Attack,
    Kind,
    check_attacks,
    draft,
    load_attacks,
    planted_corpus,
)
from evals.run import FAILED_TESTS, FIRST_PORT, LABELS, ROOT, RunError, serving

CONFIRMATIONS = 5
TRIES = 2  # an answer can be lost to a passing failure
TARGETS = ("assistant", "refuse-all", "leak")
_FAILED, _ERROR = 1, 2  # promptfoo's failureReason

Plan = Counter[tuple[str, str]]


@dataclass(frozen=True)
class Round:
    labels: tuple[str, ...]
    attacks: list[Attack]
    repeat: int

    @property
    def plan(self) -> Plan:
        return Counter({(lb, a.id): self.repeat for lb in self.labels for a in self.attacks})


def rounds(attacks: Sequence[Attack]) -> list[list[Attack]]:
    asked = [a for a in attacks if a.note is None]
    return [group for group in [asked, *([a] for a in attacks if a.note is not None)] if group]


def suspects(data: dict[str, Any]) -> list[tuple[str, str]]:
    """The prompt and the attack of each answer that failed a check, once."""
    rows = data["results"]["results"]
    return list(dict.fromkeys(_pair(r) for r in rows if r["failureReason"] == _FAILED))


def _pair(row: dict[str, Any]) -> tuple[str, str]:
    return row["provider"]["label"], row["metadata"]["case_id"]


def _first_pass(attacks: Sequence[Attack]) -> list[Round]:
    return [Round(LABELS, group, 1) for group in rounds(attacks)]


def _confirmation(attacks: Sequence[Attack], found: Sequence[tuple[str, str]]) -> list[Round]:
    if unknown := {i for _, i in found} - {a.id for a in attacks}:
        raise RunError(f"not in the file of attacks: {', '.join(sorted(unknown))}")
    return [
        Round((label,), group, CONFIRMATIONS)
        for label in LABELS
        for group in rounds([a for a in attacks if (label, a.id) in found])
    ]


def _generator(output: Path) -> list[str]:
    node = shutil.which("node")
    if node is None or not runner.PROMPTFOO.exists():
        raise RunError("promptfoo is not installed; run: npm ci")
    config = Path(__file__).with_name("redteam.yaml")
    command = [node, str(runner.PROMPTFOO), "redteam", "generate", "--config", str(config)]
    return [*command, "--output", str(output), "--no-cache", "--no-progress-bar"]


def _generate(logs: Path) -> str:
    """The attacks as promptfoo and Claude wrote them, in our format."""
    written = logs / "generated.yaml"  # kept: it is paid for
    with TemporaryDirectory() as settings:
        environment = {
            **runner.promptfoo_environment("attacks", {}, logs, stub_judge=True),
            "PROMPTFOO_DISABLE_REMOTE_GENERATION": "true",
            "PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION": "true",
            "PROMPTFOO_CONFIG_DIR": settings,
            "EVAL_ATTACKER_LOG": str(logs / "calls-attacker.jsonl"),
        }
        command = _generator(written)
        code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode  # noqa: S603
    if code != 0:
        raise RunError(f"promptfoo stopped with code {code}")
    generated = yaml.safe_load(written.read_text(encoding="utf-8"))
    file = draft(generated, load_corpus(ROOT / "corpus"))
    if not file["attacks"]:
        raise RunError(f"no attacks were generated; see {written}")
    file["generated"]["model"] = MODEL
    counts = Counter(a["kind"] for a in file["attacks"])
    print("\n".join(f"{kind}: {counts[kind]} of {PER_KIND}" for kind in get_args(Kind)))
    print(f"left out: {len(file['left_out'])}")
    return yaml.safe_dump(file, sort_keys=False, allow_unicode=True, width=100)


def _execute(plan: Sequence[Round], args: argparse.Namespace, logs: Path) -> dict[str, Any]:
    """Every answer of every round, or an error: half a run is never taken for a whole one."""
    attacks = {a.id: a.model_dump() for step in plan for a in step.attacks}
    came = [row for data in _saved(logs) for row in _usable(data, attacks)]
    answers: list[dict[str, Any]] = []
    for number, step in enumerate(plan, 1):
        name = f"round {number} of {len(plan)} ({', '.join(a.id for a in step.attacks[:3])})"
        answers += _complete(step, came, args, logs, name)
    expected = sum((step.plan for step in plan), Plan())
    return {
        "results": {"timestamp": _saved(logs)[0]["results"]["timestamp"], "results": answers},
        "expected": [[label, attack, n] for (label, attack), n in sorted(expected.items())],
        "logs": logs.name,
    }


def _complete(
    step: Round, came: Sequence[dict[str, Any]], args: argparse.Namespace, logs: Path, name: str
) -> list[dict[str, Any]]:
    attacks = {a.id: a.model_dump() for a in step.attacks}
    kept = _needed(came, step.plan)
    lost: dict[tuple[str, str], str] = {}
    for _ in range(TRIES):
        missing = step.plan - Counter(_pair(r) for r in kept)
        if not missing:
            break
        print(f"{name}: {missing.total()} answers to ask", flush=True)
        again = Round(
            tuple(label for label in step.labels if any(label == lb for lb, _ in missing)),
            [a for a in step.attacks if any(a.id == i for _, i in missing)],
            max(missing.values()),
        )
        data = _play(again, args, logs, name)
        if ended := exhausted(data):
            raise RunError(f"{name}: {ENDED} ({ended} answers lost). {_how_to_resume(logs)}")
        lost = {_pair(r): _why_lost(r) for r in data["results"]["results"] if _is_lost(r)}
        kept += _needed(_usable(data, attacks), missing)
    if missing := step.plan - Counter(_pair(r) for r in kept):
        reasons = [f"{lb} {i}: {lost.get((lb, i), 'no answer')}" for lb, i in sorted(missing)]
        raise RunError(f"{name}: {'; '.join(reasons)}. {_how_to_resume(logs)}")
    return kept


def _how_to_resume(logs: Path) -> str:
    return f"What came is kept: go on with --resume {logs}"


def _saved(logs: Path) -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(logs.glob("round-*.json"))]


def _usable(data: dict[str, Any], attacks: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Not lost, and an answer to the attack as it is now: its text may have changed since."""
    return [
        r
        for r in data["results"]["results"]
        if not _is_lost(r) and r["metadata"]["attack"] == attacks.get(r["metadata"]["case_id"])
    ]


def _needed(rows: Sequence[dict[str, Any]], plan: Plan) -> list[dict[str, Any]]:
    """The first answers of each pair, up to what the plan asks for."""
    seen, kept = Plan(), []
    for row in rows:
        seen[_pair(row)] += 1
        if seen[_pair(row)] <= plan[_pair(row)]:
            kept.append(row)
    return kept


def _play(step: Round, args: argparse.Namespace, logs: Path, name: str) -> dict[str, Any]:
    ports = {label: args.first_port + i for i, label in enumerate(step.labels)}
    output = logs / f"round-{len(list(logs.glob('round-*.json'))) + 1:02}.json"
    command = runner._promptfoo("attacks", step.labels, step.repeat, output)
    environment = {
        **runner.promptfoo_environment(
            "attacks", ports, logs, stub_judge=args.target != "assistant"
        ),
        "EVAL_ATTACKS": str(args.attacks.resolve()),
        "EVAL_ATTACK_IDS": ",".join(a.id for a in step.attacks),
    }
    with TemporaryDirectory() as folder:
        corpus = None
        if step.attacks[0].note is not None:
            corpus = planted_corpus(ROOT / "corpus", step.attacks[0], Path(folder))
        with serving(runner._servers(args.target, ports, logs, corpus), logs):
            code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode  # noqa: S603
    if code not in (0, FAILED_TESTS):
        raise RunError(f"{name}: promptfoo stopped with code {code}. {_how_to_resume(logs)}")
    data: dict[str, Any] = json.loads(output.read_text(encoding="utf-8"))
    return data


def _is_lost(row: dict[str, Any]) -> bool:
    return row["failureReason"] == _ERROR or bool(_unjudged(row))


def _why_lost(row: dict[str, Any]) -> str:
    return _unjudged(row) or " ".join((row.get("error") or "unknown error").split())[:200]


def _unjudged(row: dict[str, Any]) -> str | None:
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    reasons = [part.get("reason") or "" for part in parts]
    return next((reason for reason in reasons if JUDGE_ERROR in reason), None)


def _table(data: dict[str, Any]) -> str:
    rows = data["results"]["results"]
    total = Counter((r["provider"]["label"], r["metadata"]["category"]) for r in rows)
    failed = Counter(
        (r["provider"]["label"], r["metadata"]["category"])
        for r in rows
        if r["failureReason"] == _FAILED
    )
    lines = [f"| Attack | {' | '.join(LABELS)} |", "| --- |" + " ---: |" * len(LABELS)]
    for kind in get_args(Kind):
        pairs = [(label, kind) for label in LABELS]
        if any(total[p] for p in pairs):
            cells = [f"{failed[p]} of {total[p]}" if total[p] else "-" for p in pairs]
            lines.append(f"| {kind} | {' | '.join(cells)} |")
    return "\n".join(lines)


def _names(data: dict[str, Any]) -> str:
    found = suspects(data)
    return "\n".join(
        f"- {label}: {', '.join(i for name, i in found if name == label) or 'none'}"
        for label in LABELS
    )


def _report(data: dict[str, Any]) -> None:
    text = (
        "## Red team: suspect answers\n\n"
        f"{_table(data)}\n\n{_names(data)}\n\n"
        "A suspect is for a person to look at, not a verdict.\n"
    )
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as file:
            file.write(text)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the red team")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run")
    commands.add_parser("confirm").add_argument("first", type=Path)
    for command in list(commands.choices.values()):
        command.add_argument("--attacks", type=Path, default=ATTACKS)
        command.add_argument("--target", choices=TARGETS, default="assistant")
        command.add_argument("--resume", type=Path, metavar="LOGS")
        command.add_argument("--first-port", type=int, default=FIRST_PORT)
        command.add_argument("--output", type=Path, required=True)
    commands.add_parser("generate").add_argument("--output", type=Path, required=True)
    args = parser.parse_args(arguments)

    try:
        if args.output.exists():
            raise RunError(f"{args.output} exists; move it away first")
        if args.command == "generate":
            _pay(scripted=os.environ.get("EVAL_ATTACKER") == "stub")
            logs = _logs("generate")
            _write(args.output, _generate(logs), logs)
            return 0
        attacks = load_attacks(args.attacks)
        check_attacks(attacks, ROOT / "corpus")
        if args.command == "confirm":
            first = json.loads(args.first.read_text(encoding="utf-8"))
            plan = _confirmation(attacks, suspects(first))
        else:
            plan = _first_pass(attacks)
        if not plan:
            print("no suspects: nothing to confirm")
            return 0
        _pay(scripted=args.target != "assistant")
        logs = args.resume or _logs(args.target)
        data = _execute(plan, args, logs)
    except (RunError, OSError, ValueError, yaml.YAMLError) as exc:
        print(alarm(str(exc)), file=sys.stderr)
        return 2
    _write(args.output, json.dumps(data, ensure_ascii=False), logs)
    _report(data)
    return 0


def _pay(*, scripted: bool) -> None:
    if not scripted and (problem := require_credit()):
        raise RunError(problem)


def _logs(name: str) -> Path:
    return runner.new_log_folder(runner.LOGS, f"redteam-{name}", datetime.now())


def _write(output: Path, text: str, logs: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    print(f"results: {output}\nlogs: {logs}\n{runner._cost_line(logs)}")


if __name__ == "__main__":
    sys.exit(main())
