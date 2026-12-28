import http.client
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from datetime import datetime, tzinfo
from pathlib import Path
from typing import Self

import pytest

from evals import run
from evals.run import RunError, Server, serving


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def is_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def harness(port: int, mode: str = "oracle") -> Server:
    return Server("hardened", port, "evals.harness_server:from_environment", {"HARNESS_MODE": mode})


@pytest.fixture
def busy_port() -> Iterator[int]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        yield int(s.getsockname()[1])


def test_port_in_use_stops_with_a_clear_message(busy_port: int, tmp_path: Path) -> None:
    with pytest.raises(RunError, match=f"port {busy_port} is in use"):
        with serving([harness(busy_port)], tmp_path):
            pytest.fail("must not start")


def test_server_that_dies_is_reported_with_its_output(tmp_path: Path) -> None:
    started = time.monotonic()
    with pytest.raises(RunError, match="no-such-mode"):
        with serving([harness(free_port(), "no-such-mode")], tmp_path):
            pytest.fail("must not start")
    assert time.monotonic() - started < 15


def test_servers_are_stopped_when_the_run_fails(tmp_path: Path) -> None:
    ports = [free_port(), free_port()]
    with pytest.raises(ZeroDivisionError):
        with serving([harness(p) for p in ports], tmp_path):
            assert all(is_open(p) for p in ports)
            raise ZeroDivisionError
    assert not any(is_open(p) for p in ports)


def test_first_server_is_stopped_when_the_second_cannot_start(
    busy_port: int, tmp_path: Path
) -> None:
    first = free_port()
    with pytest.raises(RunError):
        with serving([harness(first), harness(busy_port)], tmp_path):
            pytest.fail("must not start")
    assert not is_open(first)


def test_python_is_the_current_one() -> None:
    from evals.run import promptfoo_environment

    env = promptfoo_environment("smoke", {"hardened": 9000}, Path("logs"), stub_judge=True)
    assert env["PROMPTFOO_PYTHON"] == sys.executable
    assert env["EVAL_PORT_HARDENED"] == "9000"
    assert (env["EVAL_SUITE"], env["EVAL_JUDGE"]) == ("smoke", "stub")
    assert env["PROMPTFOO_DISABLE_TELEMETRY"] == env["PROMPTFOO_DISABLE_SHARING"] == "1"


def test_an_idle_connection_stays_open(tmp_path: Path) -> None:
    """promptfoo reuses connections; uvicorn's default of 5 seconds gave random resets."""
    port = free_port()
    with serving([harness(port)], tmp_path):
        client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        client.request("GET", "/health")
        client.getresponse().read()
        connection = client.sock
        time.sleep(6)
        client.request("GET", "/health")
        assert client.getresponse().status == 200
        assert client.sock is connection
        client.close()


RESULTS = '{"results": {"results": []}}'


def fake_promptfoo(monkeypatch: pytest.MonkeyPatch, code: int, *, writes: bool) -> None:
    def command(suite: str, labels: object, repeat: int, output: Path) -> list[str]:
        script = f"open({str(output)!r}, 'w').write({RESULTS!r});" if writes else ""
        return [sys.executable, "-c", f"{script}raise SystemExit({code})"]

    monkeypatch.setattr(run, "_promptfoo", command)


def run_main(monkeypatch: pytest.MonkeyPatch, output: Path, port: int) -> int:
    arguments = ["run", "--suite", "smoke", "--target", "oracle", "--output", str(output)]
    monkeypatch.setattr(sys, "argv", [*arguments, "--first-port", str(port)])
    return run.main()


@pytest.mark.parametrize(
    ("code", "writes", "expected"),
    [(0, True, 0), (100, True, 0), (1, False, 2)],
    ids=["all-passed", "answers-failed", "promptfoo-broke"],
)
def test_exit_code_says_if_the_run_happened(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, code: int, writes: bool, expected: int
) -> None:
    fake_promptfoo(monkeypatch, code, writes=writes)
    port = free_port()
    assert run_main(monkeypatch, tmp_path / "r.json", port) == expected
    assert not is_open(port)


def test_an_old_result_is_not_taken_for_a_new_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    old = tmp_path / "r.json"
    old.write_text("{}", encoding="utf-8")
    fake_promptfoo(monkeypatch, 1, writes=False)
    assert run_main(monkeypatch, old, free_port()) == 2


def test_missing_promptfoo_says_how_to_install_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    monkeypatch.setattr(run, "LOGS", tmp_path / "logs")
    assert run_main(monkeypatch, tmp_path / "r.json", free_port()) == 2
    assert "npm ci" in capsys.readouterr().err
    assert not (tmp_path / "logs").exists()


def test_the_assistant_gets_one_server_per_prompt(tmp_path: Path) -> None:
    servers = run._servers("assistant", {"naive": 1, "hardened": 2}, tmp_path)
    assert [s.environment["ASSISTANT_PROMPT_VERSION"] for s in servers] == ["naive", "hardened"]
    assert len({s.environment["ASSISTANT_LOG"] for s in servers}) == 2


def test_the_assistant_can_read_another_corpus(tmp_path: Path) -> None:
    usual, other = (
        run._servers("assistant", {"naive": 1}, tmp_path, c)[0] for c in (None, tmp_path)
    )
    assert "ASSISTANT_CORPUS" not in usual.environment
    assert other.environment["ASSISTANT_CORPUS"] == str(tmp_path)


def test_the_report_is_written_beside_the_results(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    entry = tmp_path / "entry.js"
    entry.touch()
    monkeypatch.setattr(run, "PROMPTFOO", entry)
    monkeypatch.setattr("shutil.which", lambda _: "node")
    command = run._promptfoo("full", ("naive", "hardened"), 3, tmp_path / "full.json")
    outputs = [command[i + 1] for i, part in enumerate(command) if part == "--output"]
    assert outputs == [str(tmp_path / "full.json"), str(tmp_path / "full.html")]


def test_the_same_port_serves_again_at_once(tmp_path: Path) -> None:
    """On Linux a port just closed stays in TIME_WAIT for a minute; it is not in use."""
    port = free_port()
    with socket.create_server(("127.0.0.1", port)) as listener:
        client = socket.create_connection(("127.0.0.1", port))
        accepted, _ = listener.accept()
        accepted.close()  # the server closes first, so the wait stays on its side
        assert client.recv(1) == b""
        client.close()
    with serving([harness(port)], tmp_path):
        assert is_open(port)


def test_a_server_that_does_not_stop_is_killed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(subprocess.Popen, "terminate", lambda _: None)
    monkeypatch.setattr(run, "STOP_SECONDS", 0.5)
    port = free_port()
    with serving([harness(port)], tmp_path):
        assert is_open(port)
    assert not is_open(port)


def test_a_paid_run_stops_before_the_servers_without_credit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_promptfoo(monkeypatch, 0, writes=True)
    monkeypatch.setattr(run, "require_credit", lambda: "NO API CREDIT")
    arguments = ["run", "--suite", "smoke", "--output", str(tmp_path / "r.json")]
    monkeypatch.setattr(sys, "argv", arguments)
    assert run.main() == 2
    assert "NO API CREDIT" in capsys.readouterr().err
    assert not (tmp_path / "r.json").exists()


def test_credit_that_ends_during_the_run_is_an_alarm(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_promptfoo(monkeypatch, 100, writes=True)
    monkeypatch.setattr(run, "exhausted", lambda _: 7)
    assert run_main(monkeypatch, tmp_path / "r.json", free_port()) == 2
    assert "7 answers" in capsys.readouterr().err


def test_an_unknown_price_does_not_hide_the_alarm(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def unknown(_: Path) -> None:
        raise ValueError("no price for claude-new")

    fake_promptfoo(monkeypatch, 100, writes=True)
    monkeypatch.setattr(run, "cost", unknown)
    monkeypatch.setattr(run, "exhausted", lambda _: 7)
    assert run_main(monkeypatch, tmp_path / "r.json", free_port()) == 2
    printed = capsys.readouterr()
    assert "7 answers" in printed.err
    assert "cost unknown: no price for claude-new" in printed.out


def test_two_runs_in_the_same_second_do_not_share_the_logs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class Stopped(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> Self:
            return cls(2026, 12, 28, 8, 55, 2, tzinfo=tz)

    fake_promptfoo(monkeypatch, 0, writes=True)
    monkeypatch.setattr(run, "datetime", Stopped)
    monkeypatch.setattr(run, "LOGS", tmp_path / "logs")
    for name in ("a.json", "b.json"):
        assert run_main(monkeypatch, tmp_path / name, free_port()) == 0
    folders = sorted((tmp_path / "logs").iterdir())
    assert [f.name for f in folders] == ["20261228-085502-oracle", "20261228-085502-oracle-2"]
    assert [len(list(f.iterdir())) for f in folders] == [1, 1]
