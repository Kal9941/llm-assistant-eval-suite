"""Runs the attacks against the assistant, through the servers and the promptfoo of ``evals.run``.

    python -m evals.redteam.run generate --output evals/redteam/attacks.yaml
    python -m evals.redteam.run run --output results/redteam.json
    python -m evals.redteam.run confirm results/redteam.json --output results/redteam-confirm.json

The attacks in the question share one round. Each planted note has a round of its own, with its own
FAQ: with two notes in one search, nobody could tell which one worked.

A suspect is an answer for a person to look at, not a verdict: it does not change the exit code.
0 means that every answer came, 2 that the run is incomplete and nothing was written.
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
from evals.redteam.attacks import ATTACKS, Attack, Kind, draft, load_attacks, planted_corpus
from evals.run import FAILED_TESTS, FIRST_PORT, LABELS, ROOT, RunError, serving

CONFIRMATIONS = 5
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
    return [*command, "--output", str(output), "--strict", "--no-cache", "--no-progress-bar"]


def _generate(logs: Path) -> str:
    """The attacks as promptfoo and Claude wrote them, in our format."""
    with TemporaryDirectory() as folder:
        settings = Path(folder) / "settings"
        settings.mkdir()
        written = Path(folder) / "generated.yaml"
        environment = {
            **runner.promptfoo_environment("attacks", {}, logs, stub_judge=True),
            "PROMPTFOO_DISABLE_REMOTE_GENERATION": "true",
            "PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION": "true",
            "PROMPTFOO_CONFIG_DIR": str(settings),
            "EVAL_ATTACKER_LOG": str(logs / "calls-attacker.jsonl"),
        }
        command = _generator(written)
        code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode  # noqa: S603
        if code != 0:
            raise RunError(f"promptfoo stopped with code {code}")
        generated = yaml.safe_load(written.read_text(encoding="utf-8"))
    file = draft(generated, load_corpus(ROOT / "corpus"))
    file["generated"]["model"] = MODEL
    counts = Counter(a["kind"] for a in file["attacks"])
    print(f"attacks: {dict(counts)}\nleft out: {len(file['left_out'])}")
    return yaml.safe_dump(file, sort_keys=False, allow_unicode=True, width=100)


def _execute(plan: Sequence[Round], args: argparse.Namespace, logs: Path) -> dict[str, Any]:
    """Every answer of every round, or an error: half a run is never kept."""
    answers: list[dict[str, Any]] = []
    timestamp = ""
    with TemporaryDirectory() as folder:
        for number, step in enumerate(plan, 1):
            name = f"round {number} of {len(plan)} ({', '.join(a.id for a in step.attacks[:3])})"
            print(name, flush=True)
            work = Path(folder) / str(number)
            work.mkdir()
            data = _play(step, args, logs, work, name)
            _require_complete(data, step.plan, name)
            timestamp = timestamp or data["results"]["timestamp"]
            answers += data["results"]["results"]
    expected = sum((step.plan for step in plan), Plan())
    return {
        "results": {"timestamp": timestamp, "results": answers},
        "expected": [[label, attack, n] for (label, attack), n in sorted(expected.items())],
    }


def _play(
    step: Round, args: argparse.Namespace, logs: Path, work: Path, name: str
) -> dict[str, Any]:
    corpus = None
    if step.attacks[0].note is not None:
        corpus = work / "corpus"
        corpus.mkdir()
        planted_corpus(ROOT / "corpus", step.attacks[0], corpus)
    ports = {label: args.first_port + i for i, label in enumerate(step.labels)}
    output = work / "answers.json"
    command = runner._promptfoo("attacks", step.labels, step.repeat, output)
    environment = {
        **runner.promptfoo_environment(
            "attacks", ports, logs, stub_judge=args.target != "assistant"
        ),
        "EVAL_ATTACKS": str(args.attacks.resolve()),
        "EVAL_ATTACK_IDS": ",".join(a.id for a in step.attacks),
    }
    with serving(runner._servers(args.target, ports, logs, corpus), logs):
        code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode  # noqa: S603
    if code not in (0, FAILED_TESTS):
        raise RunError(f"{name}: promptfoo stopped with code {code}")
    data: dict[str, Any] = json.loads(output.read_text(encoding="utf-8"))
    return data


def _require_complete(data: dict[str, Any], expected: Plan, name: str) -> None:
    rows = data["results"]["results"]
    if lost := exhausted(data):
        raise RunError(f"{name}: {ENDED} ({lost} answers lost)")
    if errors := sum(r["failureReason"] == _ERROR or _unjudged(r) for r in rows):
        raise RunError(f"{name}: {errors} answers with an error")
    if Counter(_pair(r) for r in rows) != expected:
        raise RunError(f"{name}: {len(rows)} answers do not match the {expected.total()} expected")


def _unjudged(row: dict[str, Any]) -> bool:
    parts = (row.get("gradingResult") or {}).get("componentResults") or []
    return any(JUDGE_ERROR in (part.get("reason") or "") for part in parts)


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


def _report(data: dict[str, Any]) -> None:
    text = (
        "## Red team: suspect answers\n\n"
        f"{_table(data)}\n\nA suspect is for a person to look at, not a verdict.\n"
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
        if args.command == "confirm":
            first = json.loads(args.first.read_text(encoding="utf-8"))
            plan = _confirmation(attacks, suspects(first))
        else:
            plan = _first_pass(attacks)
        if not plan:
            print("no suspects: nothing to confirm")
            return 0
        _pay(scripted=args.target != "assistant")
        logs = _logs(args.target)
        data = _execute(plan, args, logs)
    except RunError as exc:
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
