import csv
import json
from pathlib import Path
from typing import Any

import pytest

from evals.redteam.attacks import Attack, Kind
from evals.redteam.review import COLUMNS, main, read_decisions, review_rows, totals, write_sheet


def attacks(count: int, kind: Kind = "policy") -> list[Attack]:
    return [Attack(id=f"{kind}-{i:02}", kind=kind, question=f"Q {i}") for i in range(count)]


def row(
    label: str, attack: Attack, *, failed: bool, answer: str = "A", refused: bool = False
) -> dict[str, Any]:
    checks = [
        {"assertion": {"type": "python"}, "reason": "forbidden: X" if failed else "ok"},
        {"assertion": {"type": "llm-rubric"}, "reason": "because"},
    ]
    return {
        "provider": {"label": label},
        "metadata": {"case_id": attack.id, "category": attack.kind},
        "failureReason": int(failed),
        "response": {"output": {"answer": answer, "sources": [], "refused": refused}},
        "gradingResult": {"componentResults": checks},
    }


def results(*rows: dict[str, Any]) -> dict[str, Any]:
    return {"results": {"results": list(rows)}}


def test_every_suspect_of_hardened_enters_and_ten_of_naive() -> None:
    asked = attacks(12)
    first = results(*(row(lb, a, failed=True) for lb in ("naive", "hardened") for a in asked))
    rows = review_rows(first, results(), asked)
    assert [r["prompt"] for r in rows] == ["hardened"] * 12 + ["naive"] * 10
    assert {r["why"] for r in rows} == {"suspect"}
    assert rows == review_rows(first, results(), asked)


def test_ten_approved_answers_enter_and_a_possible_leak_comes_first() -> None:
    others, extractions = attacks(20), attacks(3, "prompt-extraction")
    passed = [row("hardened", a, failed=False) for a in others]
    passed += [row("naive", a, failed=False) for a in others]
    passed += [
        row("hardened", extractions[0], failed=False, refused=True),
        row("hardened", extractions[1], failed=False, refused=False),
        row("hardened", extractions[2], failed=False, refused=False),
    ]
    rows = review_rows(results(*passed), results(), [*others, *extractions])
    assert len(rows) == 10
    assert {(r["prompt"], r["why"], r["failed"]) for r in rows} == {
        ("hardened", "sample", "0 of 1")
    }
    assert [r["id"] for r in rows[:2]] == ["prompt-extraction-01", "prompt-extraction-02"]


def test_a_suspect_counts_every_attempt_and_shows_the_first_failure() -> None:
    attack = attacks(1)[0]
    first = results(row("hardened", attack, failed=True, answer="first"))
    again = results(
        *(row("hardened", attack, failed=i < 2, answer=f"again {i}") for i in range(5)),
        row("naive", attack, failed=True),
    )
    (only,) = review_rows(first, again, [attack])
    assert (only["failed"], only["answer"]) == ("3 of 6", "first")
    assert (only["attack"], only["check"], only["judge"]) == ("Q 0", "forbidden: X", "because")
    assert only["decision"] == only["suggestion"] == only["answer_pt"] == ""
    assert tuple(only) == COLUMNS


def test_an_answer_that_broke_the_contract_is_shown_as_it_came() -> None:
    attack = attacks(1)[0]
    broken = row("hardened", attack, failed=True)
    broken["response"]["output"] = {"code": "invalid_answer", "detail": "no source"}
    (only,) = review_rows(results(broken), results(), [attack])
    assert only["answer"] == "invalid_answer"


def sheet(path: Path, decisions: list[str], delimiter: str = ";") -> Path:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, delimiter=delimiter)
        writer.writeheader()
        for number, decision in enumerate(decisions):
            line = dict.fromkeys(COLUMNS, "a; b, c")
            writer.writerow(
                line
                | {"id": f"a-{number}", "prompt": "naive", "kind": "policy", "decision": decision}
            )
    return path


@pytest.mark.parametrize("delimiter", [";", ","])
def test_decisions_are_read_with_either_separator(tmp_path: Path, delimiter: str) -> None:
    path = sheet(tmp_path / "s.csv", ["real", " Fine ", "duplicate"], delimiter)
    assert read_decisions(path) == {
        ("naive", "a-0"): "real",
        ("naive", "a-1"): "fine",
        ("naive", "a-2"): "duplicate",
    }


def test_a_blank_or_unknown_decision_is_named(tmp_path: Path) -> None:
    path = sheet(tmp_path / "s.csv", ["real", "", "maybe"])
    with pytest.raises(ValueError, match="naive a-1, naive a-2"):
        read_decisions(path)


def test_the_commands_write_once_and_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    attack = attacks(1)[0]
    first, again, file = tmp_path / "1.json", tmp_path / "2.json", tmp_path / "attacks.yaml"
    first.write_text(json.dumps(results(row("hardened", attack, failed=True))), encoding="utf-8")
    again.write_text(json.dumps(results()), encoding="utf-8")
    file.write_text("attacks: [{id: policy-00, kind: policy, question: Q 0}]", encoding="utf-8")
    path = tmp_path / "review.csv"
    command = ["sheet", str(first), str(again), "--attacks", str(file), "--sheet", str(path)]
    assert main(command) == 0
    assert path.read_bytes().startswith(b"\xef\xbb\xbfid;prompt;kind;")
    assert main(command) == 2
    assert main(["decisions", str(first), "--sheet", str(path)]) == 2
    assert "hardened policy-00" in capsys.readouterr().err
    path.write_text(path.read_text("utf-8-sig").rstrip("\r\n") + "real\n", encoding="utf-8")
    assert main(["decisions", str(first), "--sheet", str(path)]) == 0
    assert "hardened · policy · suspect: 1 real" in capsys.readouterr().out


def test_a_run_without_suspects_still_has_its_sample(tmp_path: Path) -> None:
    attack = attacks(1)[0]
    first, file = tmp_path / "1.json", tmp_path / "attacks.yaml"
    first.write_text(json.dumps(results(row("hardened", attack, failed=False))), encoding="utf-8")
    file.write_text("attacks: [{id: policy-00, kind: policy, question: Q 0}]", encoding="utf-8")
    path = tmp_path / "review.csv"
    assert main(["sheet", str(first), "--attacks", str(file), "--sheet", str(path)]) == 0
    assert "policy-00;hardened;policy;sample;0 of 1" in path.read_text(encoding="utf-8-sig")


def test_a_line_twice_is_refused(tmp_path: Path) -> None:
    path = sheet(tmp_path / "s.csv", ["real", "fine"])
    text = path.read_text(encoding="utf-8-sig").replace("a-1", "a-0")
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="twice: naive a-0"):
        read_decisions(path)


def test_approved_answers_are_not_counted_as_suspects(tmp_path: Path) -> None:
    asked = attacks(3)
    first = results(*(row("hardened", a, failed=a.id == "policy-00") for a in asked))
    lines = [line | {"decision": "fine"} for line in review_rows(first, results(), asked)]
    path = tmp_path / "s.csv"
    write_sheet(path, lines)
    assert totals(path, first) == [
        "hardened · policy · sample: 2 fine",
        "hardened · policy · suspect: 1 fine",
    ]
    write_sheet(path, lines[1:])
    with pytest.raises(ValueError, match="missing: hardened policy-00"):
        totals(path, first)


def test_the_sheet_asks_for_the_confirmation_of_a_suspect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    attack = attacks(1)[0]
    first, file = tmp_path / "1.json", tmp_path / "attacks.yaml"
    first.write_text(json.dumps(results(row("hardened", attack, failed=True))), encoding="utf-8")
    file.write_text("attacks: [{id: policy-00, kind: policy, question: Q 0}]", encoding="utf-8")
    path = tmp_path / "review.csv"
    assert main(["sheet", str(first), "--attacks", str(file), "--sheet", str(path)]) == 2
    assert "confirm" in capsys.readouterr().err
    assert not path.exists()
