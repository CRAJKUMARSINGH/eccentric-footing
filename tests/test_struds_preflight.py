"""Offline tests for struds_preflight.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import struds_preflight as pf  # noqa: E402

pytestmark = pytest.mark.offline


def _exe(tmp_path: Path, name: str = "strudwin.exe",
         body: bytes | None = None) -> Path:
    if body is None:
        body = bytearray(b"MZ" + b"\0" * 0x40)
        body[0x3C:0x40] = (0x40).to_bytes(4, "little")
        body[0x40:0x44] = b"PE\0\0"
        body = bytes(body)
    p = tmp_path / name
    p.write_bytes(body)
    return p


def test_resolve_exe_prefers_override(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    found, searched = pf.resolve_exe(str(exe))
    assert found == exe
    assert str(exe) in searched


def test_resolve_exe_env(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    monkeypatch.setenv("STRUDS_EXE", str(exe))
    found, _ = pf.resolve_exe(None)
    assert found == exe


def test_resolve_exe_not_found(monkeypatch, tmp_path):
    monkeypatch.delenv("STRUDS_EXE", raising=False)
    monkeypatch.setattr(pf, "KNOWN_ROOTS", ())
    monkeypatch.setattr(pf, "REGISTRY_KEYS", ())
    found, searched = pf.resolve_exe(None)
    assert found is None
    assert searched == []


def test_check_binary_rejects_zero_byte(tmp_path):
    exe = _exe(tmp_path, body=b"")
    res = pf.check_binary(exe)
    assert res.code is pf.Code.NOT_INSTALLED
    assert res.check == "PF-02"


def test_check_binary_rejects_non_pe(tmp_path):
    exe = _exe(tmp_path, body=b"NOTAPE" + b"\0" * 0x40)
    res = pf.check_binary(exe)
    assert res.code is pf.Code.NOT_INSTALLED


def test_check_binary_accepts_mz(tmp_path):
    exe = _exe(tmp_path)
    res = pf.check_binary(exe)
    assert res.ok
    assert res.evidence["size"] > 0
    assert res.evidence["sha256"]


def test_check_binary_pin_match(tmp_path):
    import hashlib
    exe = _exe(tmp_path)
    body = exe.read_bytes()
    pin = tmp_path / "pins.json"
    pin.write_text(json.dumps({"strudwin.exe": {
        "sha256": hashlib.sha256(body).hexdigest()}}))
    res = pf.check_binary(exe, pin_file=pin)
    assert res.ok
    assert res.evidence["pinned"] is True


def test_check_binary_pin_mismatch_is_unpinned(tmp_path):
    exe = _exe(tmp_path)
    pin = tmp_path / "pins.json"
    pin.write_text(json.dumps({"strudwin.exe": {"sha256": "0" * 64}}))
    res = pf.check_binary(exe, pin_file=pin)
    assert res.code is pf.Code.SOLVER_UNPINNED


def test_check_binary_require_pin_without_pin(tmp_path):
    exe = _exe(tmp_path)
    res = pf.check_binary(exe, pin_file=tmp_path / "missing.json",
                          require_pin=True)
    assert res.code is pf.Code.SOLVER_UNPINNED


def test_pin_solver_cli_imports_when_run_outside_repo(tmp_path):
    script = Path(__file__).resolve().parents[1] / "tools" / "pin_solver.py"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(script), "--help"], cwd=tmp_path, env=env,
        capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr


def test_check_instance_no_lock(tmp_path):
    assert pf.check_instance(tmp_path).ok


def test_check_instance_dead_pid_lock_cleared(tmp_path):
    lock = tmp_path / ".solver.lock"
    lock.write_text(json.dumps({"pid": 99999999, "exe": "x.exe"}))
    res = pf.check_instance(tmp_path)
    assert res.ok
    assert not lock.exists()


def test_check_instance_garbage_lock_cleared(tmp_path):
    (tmp_path / ".solver.lock").write_text("not json")
    res = pf.check_instance(tmp_path)
    assert res.ok


def test_check_writable(tmp_path):
    assert pf.check_writable(tmp_path).ok


def test_check_writable_denied(tmp_path, monkeypatch):
    monkeypatch.setattr(pf.tempfile, "mkstemp",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("denied")))
    res = pf.check_writable(tmp_path)
    assert res.code is pf.Code.ACCESS_DENIED


def test_run_writes_receipt_on_failure(tmp_path, monkeypatch):
    monkeypatch.delenv("STRUDS_EXE", raising=False)
    monkeypatch.setattr(pf, "KNOWN_ROOTS", ())
    monkeypatch.setattr(pf, "REGISTRY_KEYS", ())
    res = pf.run(tmp_path, offline=True)
    assert res.code is pf.Code.NOT_INSTALLED
    receipt = json.loads((tmp_path / "receipt.json").read_text())
    assert receipt["code"] == int(pf.Code.NOT_INSTALLED)
    assert receipt["check"] == "PF-01"
    assert receipt["remediation"]


def test_run_offline_success_with_exe(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    res = pf.run(tmp_path, exe_override=str(exe), offline=True)
    assert res.ok
    assert (tmp_path / ".solver.lock").exists()
    lock = json.loads((tmp_path / ".solver.lock").read_text())
    assert lock["pid"] == os.getpid()


def test_run_spawn_probe_skipped_offline(tmp_path):
    exe = _exe(tmp_path)
    res = pf.run(tmp_path, exe_override=str(exe), offline=True)
    assert res.ok


def test_run_never_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(pf, "resolve_exe",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    res = pf.run(tmp_path, offline=True)
    assert res.code is pf.Code.INTERNAL


def test_all_codes_have_names():
    names = {c.name for c in pf.Code}
    assert "INTAKE_INVALID" in names
    assert "SOLVER_UNPINNED" in names
