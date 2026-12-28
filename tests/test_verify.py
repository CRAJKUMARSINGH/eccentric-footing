import pytest

from tools import verify


def fake(monkeypatch, codes):
    calls = []

    def run(name, cmd, cwd):
        calls.append(name)
        return name, codes.get(name, 0), f"{name} output"

    monkeypatch.setattr(verify, "run", run)
    monkeypatch.setattr(verify, "preflight", lambda: None)
    return calls


def test_all_phases_pass(monkeypatch, capsys):
    fake(monkeypatch, {})
    assert verify.main([]) == 0
    assert "phase(s) passed" in capsys.readouterr().out


def test_every_phase_runs_even_after_a_failure(monkeypatch):
    calls = fake(monkeypatch, {"lint": 1})
    verify.main([])
    # ``gate`` is an alias for ``repo`` kept for ``--phase gate``; default skips it.
    assert calls == [name for name, _, _ in verify.PHASES if name != "gate"]


def test_gate_alias_still_runs_when_selected(monkeypatch):
    calls = fake(monkeypatch, {"gate": 0})
    assert verify.main(["--phase", "gate"]) == 0
    assert calls == ["gate"]


def test_failed_phase_output_is_printed_and_passing_is_not(monkeypatch, capsys):
    fake(monkeypatch, {"lint": 1})
    verify.main([])
    out = capsys.readouterr().out
    assert "=== lint failed ===" in out
    assert "=== fmt failed ===" not in out


def test_every_failed_phase_is_named(monkeypatch, capsys):
    fake(monkeypatch, {name: 1 for name, _, _ in verify.PHASES})
    assert verify.main([]) == 1
    expected = sum(1 for name, _, _ in verify.PHASES if name != "gate")
    assert f"{expected} phase(s) failed" in capsys.readouterr().out


def test_preflight_problem_stops_everything(monkeypatch, capsys):
    calls = fake(monkeypatch, {})
    monkeypatch.setattr(verify, "preflight", lambda: "no venv")
    assert verify.main([]) == verify.EXIT_PREFLIGHT
    assert calls == []
    assert "no venv" in capsys.readouterr().err


def test_phase_selects_one(monkeypatch):
    calls = fake(monkeypatch, {n: 0 for n, _, _ in verify.PHASES})
    assert verify.main(["--phase", "lint"]) == 0
    assert calls == ["lint"]


def test_phase_is_repeatable(monkeypatch):
    calls = fake(monkeypatch, {n: 0 for n, _, _ in verify.PHASES})
    verify.main(["--phase", "docs", "--phase", "test"])
    assert calls == ["docs", "test"]


def test_phase_order_follows_PHASES_not_argv(monkeypatch):
    calls = fake(monkeypatch, {n: 0 for n, _, _ in verify.PHASES})
    verify.main(["--phase", "test", "--phase", "docs"])
    assert calls == ["docs", "test"]


def test_unknown_phase_fails_before_running(monkeypatch, capsys):
    monkeypatch.setattr(verify, "preflight", lambda: None)
    monkeypatch.setattr(verify, "run", lambda *a: pytest.fail("should not run"))
    with pytest.raises(SystemExit):
        verify.main(["--phase", "typo"])


def test_phase_announcement_goes_to_stderr(monkeypatch, capsys):
    fake(monkeypatch, {n: 0 for n, _, _ in verify.PHASES})
    verify.main(["--phase", "docs"])
    captured = capsys.readouterr()
    assert "── docs" in captured.err
    assert "── docs" not in captured.out


def test_changelog_runs_before_test():
    names = [n for n, _, _ in verify.PHASES]
    assert names.index("changelog") < names.index("test")


def test_preflight_reports_a_missing_console_script(monkeypatch, capsys):
    real = verify.importlib.util.find_spec
    monkeypatch.setattr(verify.importlib.util, "find_spec",
                        lambda n: None if n == "struds.cli" else real(n))
    verify.main([])
    assert "console script" in capsys.readouterr().err


def test_preflight_reports_an_old_python(monkeypatch):
    monkeypatch.setattr(verify.sys, "version_info", (3, 10, 0))
    assert "3.11" in verify.preflight()


def test_preflight_names_bootstrap_for_a_missing_package(monkeypatch):
    real = verify.importlib.util.find_spec
    monkeypatch.setattr(verify.importlib.util, "find_spec",
                        lambda n: None if n == "struds" else real(n))
    assert "bootstrap" in verify.preflight()


def test_phases_are_argument_lists_not_shell_strings():
    for name, cmd, _ in verify.PHASES:
        assert isinstance(name, str) and name
        assert isinstance(cmd, list) and cmd


def test_every_phase_name_is_unique():
    names = [name for name, _, _ in verify.PHASES]
    assert len(names) == len(set(names))


def test_optional_phase_exit_five_is_a_skip_only_with_the_desktop_message(monkeypatch):
    def run(name, cmd, cwd):
        if name == "test-struds":
            return name, 5, "strudwin.exe not found -- set STRUDS_EXE"
        return name, 0, f"{name} output"

    monkeypatch.setattr(verify, "run", run)
    monkeypatch.setattr(verify, "preflight", lambda: None)
    assert verify.main(["--phase", "test-struds"]) == 0


def test_optional_phase_exit_five_without_the_message_is_a_failure(monkeypatch):
    # Exit 5 is also pytest's "no tests collected"; a misspelled marker must
    # not masquerade as a desktop skip.
    monkeypatch.setattr(verify, "run", lambda name, cmd, cwd: (name, 5, "no tests ran"))
    monkeypatch.setattr(verify, "preflight", lambda: None)
    assert verify.main(["--phase", "test-struds"]) == 1
