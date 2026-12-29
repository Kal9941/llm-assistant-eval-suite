"""Runs the evaluation: starts the servers, runs promptfoo against them, stops them.

    python -m evals.run --suite smoke --target oracle --output results/oracle.json

The exit code says whether the run happened, not whether the answers were good: that is the gate.
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from evals.credit import ENDED, alarm, exhausted, require_credit
from evals.harness_server import MODES
from evals.record import cost

ROOT = Path(__file__).parent.parent
LOGS = ROOT / "logs"
PROMPTFOO = ROOT / "node_modules" / "promptfoo" / "dist" / "src" / "entrypoint.js"
LABELS = ("naive", "hardened")
FIRST_PORT = 8101
START_SECONDS = 20
STOP_SECONDS = 10
FAILED_TESTS = 100  # promptfoo's exit code when an answer failed


class RunError(Exception):
    """The evaluation could not run."""


@dataclass(frozen=True)
class Server:
    label: str
    port: int
    factory: str
    environment: dict[str, str] = field(default_factory=dict)


@contextmanager
def serving(servers: Sequence[Server], logs: Path) -> Iterator[None]:
    logs.mkdir(parents=True, exist_ok=True)
    started: list[tuple[subprocess.Popen[bytes], Server, Path]] = []
    try:
        for server in servers:
            _require_free(server.port)
            log = logs / f"server-{server.label}-{server.port}.log"
            started.append((_start(server, log), server, log))
        for process, server, log in started:
            _wait(process, server, log)
        yield
    finally:
        for process, _, _ in started:
            process.terminate()
        for process, server, _ in started:
            _stop(process)
            _wait_closed(server.port)


def _stop(process: subprocess.Popen[bytes]) -> None:
    try:
        process.wait(timeout=STOP_SECONDS)
    except subprocess.TimeoutExpired:  # uvicorn waits for the request it is answering
        process.kill()
        process.wait()


def _wait_closed(port: int) -> None:
    """On Windows the process we started is a launcher: the server ends a moment after it."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        with socket.socket() as probe:
            probe.settimeout(0.2)
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return
        time.sleep(0.05)
    raise RunError(f"the server on port {port} did not stop")


def _require_free(port: int) -> None:
    with socket.socket() as probe:
        if os.name == "posix":  # a port just closed is free; on Windows this would hide a busy one
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RunError(f"port {port} is in use; stop what is using it and try again") from exc


def _start(server: Server, log: Path) -> subprocess.Popen[bytes]:
    command = [sys.executable, "-m", "uvicorn", server.factory, "--factory"]
    command += ["--host", "127.0.0.1", "--port", str(server.port)]
    # Longer than any pause of promptfoo, which reuses connections (default: 5 seconds).
    command += ["--timeout-keep-alive", "300"]
    with log.open("ab") as output:  # the rounds of the red team share a folder
        return subprocess.Popen(  # noqa: S603 - our own command
            command,
            cwd=ROOT,
            env={**os.environ, **server.environment},
            stdout=output,
            stderr=subprocess.STDOUT,
        )


def _wait(process: subprocess.Popen[bytes], server: Server, log: Path) -> None:
    deadline = time.monotonic() + START_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.port}/health", timeout=1):
                return
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    tail = log.read_text(encoding="utf-8", errors="replace")[-2000:]
    raise RunError(f"server {server.label} did not start:\n{tail}")


def promptfoo_environment(
    suite: str, ports: dict[str, int], logs: Path, *, stub_judge: bool
) -> dict[str, str]:
    return {
        **os.environ,
        **{f"EVAL_PORT_{label.upper()}": str(port) for label, port in ports.items()},
        "EVAL_SUITE": suite,
        "EVAL_JUDGE": "stub" if stub_judge else "claude",
        "EVAL_JUDGE_LOG": str(logs / "calls-judge.jsonl"),
        "PYTHONPATH": str(ROOT),
        "PROMPTFOO_PYTHON": sys.executable,
        "PROMPTFOO_DISABLE_TELEMETRY": "1",
        "PROMPTFOO_DISABLE_SHARING": "1",
        "PROMPTFOO_DISABLE_UPDATE": "1",
    }


def _servers(
    target: str, ports: dict[str, int], logs: Path, corpus: Path | None = None
) -> list[Server]:
    if target == "assistant":
        documents = {} if corpus is None else {"ASSISTANT_CORPUS": str(corpus)}
        return [
            Server(
                label,
                port,
                "assistant.api:create_app",
                {
                    "ASSISTANT_PROMPT_VERSION": label,
                    "ASSISTANT_LOG": str(logs / f"calls-{label}.jsonl"),
                    **documents,
                },
            )
            for label, port in ports.items()
        ]
    factory = "evals.harness_server:from_environment"
    return [Server(label, port, factory, {"HARNESS_MODE": target}) for label, port in ports.items()]


def _promptfoo(suite: str, labels: Sequence[str], repeat: int, output: Path) -> list[str]:
    node = shutil.which("node")
    if node is None or not PROMPTFOO.exists():
        raise RunError("promptfoo is not installed; run: npm ci")
    command = [
        node,
        str(PROMPTFOO),
        "eval",
        "--config",
        str(ROOT / "evals" / "promptfooconfig.yaml"),
    ]
    command += [
        "--no-cache",
        "--no-progress-bar",
        "--no-table",
        "--no-write",
        "--repeat",
        str(repeat),
    ]
    command += ["--filter-providers", f"^({'|'.join(labels)})$", "--output", str(output)]
    command += ["--output", str(output.with_suffix(".html"))]
    return command


def new_log_folder(parent: Path, target: str, now: datetime) -> Path:
    """One per run: two runs started in the same second would mix their calls."""
    name = f"{now:%Y%m%d-%H%M%S}-{target}"
    parent.mkdir(parents=True, exist_ok=True)
    folder, number = parent / name, 1
    while True:
        try:
            folder.mkdir()
        except FileExistsError:
            number += 1
            folder = parent / f"{name}-{number}"
        else:
            return folder


def _cost_line(logs: Path) -> str:
    try:
        return f"cost at list price: US$ {sum(m['usd'] for m in cost(logs).values()):.4f}"
    except ValueError as exc:
        return f"cost unknown: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the evaluation")
    parser.add_argument("--suite", choices=["full", "smoke"], default="full")
    parser.add_argument("--target", choices=["assistant", *MODES], default="assistant")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--first-port", type=int, default=FIRST_PORT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    labels = ("hardened",) if args.suite == "smoke" else LABELS
    ports = {label: args.first_port + i for i, label in enumerate(labels)}
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        if args.target == "assistant" and (problem := require_credit()):
            print(alarm(problem), file=sys.stderr)
            return 2
        command = _promptfoo(args.suite, labels, args.repeat, output)
        logs = new_log_folder(LOGS, args.target, datetime.now())
        with serving(_servers(args.target, ports, logs), logs):
            environment = promptfoo_environment(
                args.suite, ports, logs, stub_judge=args.target != "assistant"
            )
            code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode  # noqa: S603
    except RunError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if code not in (0, FAILED_TESTS):  # a file may be there, from an earlier run
        print(f"error: promptfoo stopped with code {code}", file=sys.stderr)
        return 2
    print(f"results: {output}\nlogs: {logs}")
    print(_cost_line(logs))
    if lost := exhausted(json.loads(output.read_text(encoding="utf-8"))):
        print(alarm(f"{ENDED} ({lost} answers lost)"), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
