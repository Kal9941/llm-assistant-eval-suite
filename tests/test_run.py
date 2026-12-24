import http.client
import socket
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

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
