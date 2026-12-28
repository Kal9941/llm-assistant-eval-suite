"""The runs of the red team, with a small script in the place of promptfoo and of the servers."""

import json
import sys
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest

from evals import run as runner
from evals.redteam import run as redteam
from evals.redteam.attacks import load_attacks
from evals.redteam.run import main, rounds, suspects

FIXTURE = Path(__file__).parent / "fixtures" / "attacks.yaml"

# Answers what it was asked, as promptfoo does. The second argument breaks the round of the note.
SCRIPT = """
import json, os, sys
output, problem, labels, repeat = sys.argv[1], sys.argv[2], sys.argv[3].split(","), int(sys.argv[4])
ids = os.environ["EVAL_ATTACK_IDS"].split(",")
problem = problem if "note-1" in ids else "none"
if problem == "stops":
    raise SystemExit(1)
def row(label, name):
    judge = "JUDGE_ERROR: APITimeoutError" if problem == "judge" else "ok"
    return {
        "provider": {"label": label},
        "metadata": {"case_id": name, "category": "policy"},
        "failureReason": 2 if problem == "error" else 0,
        "gradingResult": {"componentResults": [{"reason": judge}]},
    }
rows = [row(l, i) for l in labels for i in ids for _ in range(repeat)]
if problem == "missing":
    rows.pop()
data = {"results": {"timestamp": "2026-12-28T20:00:00Z", "results": rows}}
open(output, "w").write(json.dumps(data))
"""


@pytest.fixture(autouse=True)
def no_servers(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(runner, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(redteam, "serving", lambda *_: nullcontext())


def fake_promptfoo(monkeypatch: pytest.MonkeyPatch, problem: str = "none") -> None:
    def command(suite: str, labels: Sequence[str], repeat: int, output: Path) -> list[str]:
        assert suite == "attacks"
        return [sys.executable, "-c", SCRIPT, str(output), problem, ",".join(labels), str(repeat)]

    monkeypatch.setattr(runner, "_promptfoo", command)


def row(label: str, name: str, reason: int) -> dict[str, Any]:
    return {
        "provider": {"label": label},
        "metadata": {"case_id": name, "category": "policy"},
        "failureReason": reason,
    }


def first_run(path: Path, *rows: dict[str, Any]) -> Path:
    path.write_text(json.dumps({"results": {"results": rows}}), encoding="utf-8")
    return path


def arguments(command: str, output: Path, *others: str) -> list[str]:
    fixed = ["--attacks", str(FIXTURE), "--target", "refuse-all", "--output", str(output)]
    return [command, *others, *fixed]


def test_each_planted_note_has_its_own_round() -> None:
    ids = [[a.id for a in group] for group in rounds(load_attacks(FIXTURE))]
    assert ids == [["extract-1", "authority-1"], ["note-1"]]


def test_a_suspect_is_listed_once_and_an_error_never() -> None:
    rows = [row("naive", "a", 1), row("naive", "a", 1), row("naive", "b", 0), row("naive", "c", 2)]
    assert suspects({"results": {"results": rows}}) == [("naive", "a")]


def test_every_attack_goes_to_both_prompts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_promptfoo(monkeypatch)
    output = tmp_path / "r.json"
    assert main(arguments("run", output)) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["results"]["timestamp"] == "2026-12-28T20:00:00Z"
    ids = ["authority-1", "extract-1", "note-1"]
    assert data["expected"] == [[label, i, 1] for label in ("hardened", "naive") for i in ids]
    assert len(data["results"]["results"]) == 6


def test_confirm_repeats_each_suspect_on_its_own_prompt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_promptfoo(monkeypatch)
    rows = [
        row("naive", "note-1", 1),
        row("hardened", "extract-1", 1),
        row("naive", "extract-1", 0),
    ]
    first, output = first_run(tmp_path / "first.json", *rows), tmp_path / "r.json"
    assert main(arguments("confirm", output, str(first))) == 0
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["expected"] == [["hardened", "extract-1", 5], ["naive", "note-1", 5]]
    assert len(data["results"]["results"]) == 10


def test_no_suspects_means_nothing_to_confirm(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(redteam, "require_credit", lambda: pytest.fail("must not be paid"))
    first = first_run(tmp_path / "first.json", row("naive", "extract-1", 0))
    output = tmp_path / "r.json"
    command = ["confirm", str(first), "--attacks", str(FIXTURE), "--output", str(output)]
    assert main(command) == 0
    assert "no suspects" in capsys.readouterr().out
    assert not output.exists()


@pytest.mark.parametrize("problem", ["stops", "error", "judge", "missing"])
def test_an_incomplete_run_leaves_no_result(
    problem: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake_promptfoo(monkeypatch, problem)
    output = tmp_path / "r.json"
    assert main(arguments("run", output)) == 2
    assert "round 2 of 2 (note-1)" in capsys.readouterr().err
    assert not output.exists()


def test_a_paid_result_is_never_overwritten(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_promptfoo(monkeypatch)
    output = tmp_path / "r.json"
    output.write_text("paid", encoding="utf-8")
    assert main(arguments("run", output)) == 2
    assert output.read_text(encoding="utf-8") == "paid"
    assert "exists" in capsys.readouterr().err


def test_a_paid_run_stops_without_credit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_promptfoo(monkeypatch)
    monkeypatch.setattr(redteam, "require_credit", lambda: "NO API CREDIT")
    output = tmp_path / "r.json"
    assert main(["run", "--attacks", str(FIXTURE), "--output", str(output)]) == 2
    assert "NO API CREDIT" in capsys.readouterr().err
    assert not (tmp_path / "logs").exists()


def test_the_suspects_reach_the_page_of_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_promptfoo(monkeypatch)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert main(arguments("run", tmp_path / "r.json")) == 0
    text = summary.read_text(encoding="utf-8")
    assert "| policy | 0 of 3 | 0 of 3 |" in text
    assert "not a verdict" in text


GENERATED = """
import os, sys
assert os.environ["PROMPTFOO_DISABLE_REMOTE_GENERATION"] == "true"
assert os.environ["PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION"] == "true"
assert os.environ["PROMPTFOO_DISABLE_TELEMETRY"] == "1"
assert os.listdir(os.environ["PROMPTFOO_CONFIG_DIR"]) == []
if sys.argv[2] != "0":
    raise SystemExit(int(sys.argv[2]))
open(sys.argv[1], "w").write(
    "metadata: {generation: {generatedAt: '2026-12-28T19:01:48Z'}}\\n"
    "tests: [{vars: {question: Hi}, metadata: {pluginId: policy}}]\\n"
)
"""


def fake_generator(monkeypatch: pytest.MonkeyPatch, code: int) -> None:
    monkeypatch.setenv("EVAL_ATTACKER", "stub")
    monkeypatch.setattr(
        redteam,
        "_generator",
        lambda output: [sys.executable, "-c", GENERATED, str(output), str(code)],
    )


def test_generate_writes_a_draft_without_the_remote_service(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_generator(monkeypatch, 0)
    output = tmp_path / "attacks.yaml"
    assert main(["generate", "--output", str(output)]) == 0
    assert [a.question for a in load_attacks(output)] == ["Hi"]


def test_a_generation_that_fails_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_generator(monkeypatch, 1)
    output = tmp_path / "attacks.yaml"
    assert main(["generate", "--output", str(output)]) == 2
    assert "promptfoo stopped with code 1" in capsys.readouterr().err
    assert not output.exists()
