
import pytest

from tools import bootstrap


def test_venv_python_posix(monkeypatch):
    monkeypatch.setattr(bootstrap.os, "name", "posix")
    assert str(bootstrap.venv_python()).endswith(("bin/python", "bin\\python"))


def test_venv_python_windows(monkeypatch):
    monkeypatch.setattr(bootstrap.os, "name", "nt")
    assert str(bootstrap.venv_python()).endswith("Scripts\\python.exe") or \
        str(bootstrap.venv_python()).endswith("Scripts/python.exe")


def test_activate_hint_posix(monkeypatch):
    monkeypatch.setattr(bootstrap.os, "name", "posix")
    assert bootstrap.activate_hint() == "source .venv/bin/activate"


def test_activate_hint_windows(monkeypatch):
    monkeypatch.setattr(bootstrap.os, "name", "nt")
    assert "Activate.ps1" in bootstrap.activate_hint()


def test_existing_venv_is_refused(tmp_path):
    (tmp_path / ".venv").mkdir()
    with pytest.raises(bootstrap.BootstrapError, match="already exists"):
        bootstrap.build(venv=tmp_path / ".venv")


def test_force_rebuilds(tmp_path, monkeypatch):
    venv = tmp_path / ".venv"
    venv.mkdir()
    calls = []
    monkeypatch.setattr(bootstrap.subprocess, "run",
                        lambda cmd, **k: calls.append(cmd))
    monkeypatch.setattr(bootstrap, "venv_python", lambda v: venv / "bin" / "python")
    (venv / "bin").mkdir()
    (venv / "bin" / "python").write_text("")
    bootstrap.build(venv=venv, force=True)
    assert calls[0][:3] == [bootstrap.sys.executable, "-m", "venv"]


def test_installs_through_the_venv_interpreter(tmp_path, monkeypatch):
    venv = tmp_path / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").write_text("")
    monkeypatch.setattr(bootstrap, "venv_python", lambda v: venv / "bin" / "python")
    calls = []
    monkeypatch.setattr(bootstrap.subprocess, "run",
                        lambda cmd, **k: calls.append(cmd))
    bootstrap.build(venv=venv, force=True)
    installs = [c for c in calls if "install" in c]
    assert installs
    assert all(c[0] == str(venv / "bin" / "python") for c in installs)


def test_missing_venv_python_is_reported(tmp_path, monkeypatch):
    venv = tmp_path / ".venv"
    monkeypatch.setattr(bootstrap.subprocess, "run", lambda cmd, **k: None)
    with pytest.raises(bootstrap.BootstrapError, match="is missing"):
        bootstrap.build(venv=venv, force=True)


def test_main_reports_a_refusal(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bootstrap, "VENV", tmp_path / ".venv")
    (tmp_path / ".venv").mkdir()
    assert bootstrap.main([]) == 1
    assert "already exists" in capsys.readouterr().err


def test_main_reports_an_install_failure(monkeypatch, capsys):
    def boom(cmd, **k):
        if "install" in cmd:
            raise bootstrap.subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(bootstrap, "build", lambda force=False: (_ for _ in ()).throw(
        bootstrap.subprocess.CalledProcessError(1, "pip")))
    assert bootstrap.main([]) == 1
    assert "install failed" in capsys.readouterr().err


def test_main_prints_the_activate_line(monkeypatch, capsys):
    monkeypatch.setattr(bootstrap, "build", lambda force=False: "python")
    assert bootstrap.main([]) == 0
    assert "activate" in capsys.readouterr().out.lower()
