"""Patch 008 B1.3: the delegated lane is reachable from production.

Proves the wiring ``lane_entry -> select_driver -> pipeline.run`` for the
delegated lane, and that the default (preflight-only) never touches the
desktop.  Both run offline: the solver resolution and pin check are stubbed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import struds_driver  # noqa: E402
from struds_driver import StrudsDriver  # noqa: E402
from tools import lane_entry  # noqa: E402


def _fake_solver(monkeypatch, tmp_path):
    """Stub PF-01/PF-03 so the lane runs with no STRUDWIN install."""
    import struds_preflight as pf
    import struds_session
    from tools import preflight
    # Patch 011 E4: --execute takes the desktop session lock; keep the test's
    # lock out of the repo root (and away from a real run on a solver box).
    monkeypatch.setattr(struds_session, "DEFAULT_LOCK", tmp_path / "session.lock")
    monkeypatch.setattr(preflight, "is_elevated", lambda: True)
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\x00" * 62)
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None, **kw: (exe, [str(exe)]))
    monkeypatch.setattr(
        pf, "check_binary",
        lambda path, **kw: pf.Result(pf.Code.OK, "PF-03", "pinned"))
    return exe


def test_lane_entry_delegated_constructs_real_driver(tmp_path, monkeypatch):
    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _fake_solver(monkeypatch, tmp_path)
    monkeypatch.setenv("ECC_LANE", "delegated")
    monkeypatch.setattr(struds_driver, "LANE", "delegated")
    intake = tmp_path / "intake.json"
    intake.write_text(json.dumps({"member_schedule": {
        "beam_section": "B300x450", "column_section": "C230x450"}}),
        encoding="utf-8")
    captured: dict = {}
    monkeypatch.setattr(
        "pipeline.run",
        lambda rd, st, drv, exe: captured.update(rd=rd, st=st, drv=drv, exe=exe) or 0)

    rc = lane_entry.main(["--intake", str(intake), "--execute"])

    assert rc == 0
    assert isinstance(captured["drv"], StrudsDriver)
    assert captured["drv"].sections == ("B300x450", "C230x450")
    assert captured["rd"].name == captured["st"].run_id


@pytest.mark.parametrize("elevated", [False, None])
def test_lane_entry_refuses_unelevated_delegated_run(tmp_path, monkeypatch, elevated):
    import struds_preflight as pf
    from tools import preflight

    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _fake_solver(monkeypatch, tmp_path)
    monkeypatch.setenv("ECC_LANE", "delegated")
    monkeypatch.setattr(struds_driver, "LANE", "delegated")
    monkeypatch.setattr(preflight, "is_elevated", lambda: elevated)
    intake = tmp_path / "intake.json"
    intake.write_text(json.dumps({"member_schedule": {
        "beam_section": "verified-beam", "column_section": "verified-column"}}),
        encoding="utf-8")

    def _boom(*_args, **_kwargs):
        raise AssertionError("unelevated execution must not reach the pipeline")

    monkeypatch.setattr("pipeline.run", _boom)

    rc = lane_entry.main(["--intake", str(intake), "--execute"])

    assert rc == int(pf.Code.ACCESS_DENIED)
    run_dirs = [d for d in (tmp_path / "output" / "runs").iterdir() if d.is_dir()]
    receipt = json.loads((run_dirs[0] / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["code"] == int(pf.Code.ACCESS_DENIED)
    assert receipt["check"] == "PF-09"
    assert receipt["evidence"]["elevated"] is elevated
    assert "Administrator" in receipt["message"]


def test_lane_entry_default_is_preflight_only(tmp_path, monkeypatch):
    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    _fake_solver(monkeypatch, tmp_path)
    intake = tmp_path / "intake.json"
    intake.write_text("{}", encoding="utf-8")

    def _boom(*a, **k):
        raise AssertionError("default lane_entry must not reach the desktop")

    monkeypatch.setattr("pipeline.run", _boom)
    monkeypatch.setattr(struds_driver, "select_driver", _boom)

    assert lane_entry.main(["--intake", str(intake)]) == 0

    run_dirs = [d for d in (tmp_path / "output" / "runs").iterdir() if d.is_dir()]
    assert run_dirs, "no run record created"
    state = json.loads(
        (run_dirs[0] / "pipeline_state.json").read_text(encoding="utf-8"))
    assert state["terminal"] == "DONE"
