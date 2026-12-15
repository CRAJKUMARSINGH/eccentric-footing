import pytest

from tools import gate_footing


def test_every_gate_has_a_unique_id():
    ids = [g.id for g in gate_footing.GATES]
    assert len(ids) == len(set(ids))


def test_all_gates_pass():
    assert gate_footing.main([]) == 0


def test_only_selects_one(capsys):
    assert gate_footing.main(["--only", "G06"]) == 0
    out = capsys.readouterr().out
    assert "G06" in out and "G01" not in out


def test_unknown_gate_is_exit_two():
    assert gate_footing.main(["--only", "G99"]) == 2


def test_skip_does_not_fail_the_run(monkeypatch):
    monkeypatch.setattr(gate_footing, "GATES",
                        [gate_footing.Gate("G00", "x", lambda: ("skip", "n/a"))])
    assert gate_footing.main([]) == 0


def test_fail_fails_the_run(monkeypatch):
    monkeypatch.setattr(gate_footing, "GATES",
                        [gate_footing.Gate("G00", "x", lambda: ("fail", "no"))])
    assert gate_footing.main([]) == 1
