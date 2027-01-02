"""Offline tests for the P0 'solver unavailable' preflight gate.

Covers tools/preflight.py usable_exe / find_struds_exe / find_design_exe and
the run_struds_pipeline.py --execute failure receipt. Never touches the
desktop or a real STRUDS install — all paths are tmp_path fixtures.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import preflight  # noqa: E402

# The install-path search, the readiness report and --execute are Windows-only
# by design (tools/preflight.py and run_struds_pipeline.py both check the
# platform first). These proofs run on the Windows CI leg; elsewhere there is
# nothing for them to exercise.
windows_only = pytest.mark.skipif(
    sys.platform != "win32",
    reason="STRUDS install discovery and --execute exist only on Windows")


@pytest.fixture
def fake_install(tmp_path, monkeypatch):
    """An isolated STRUDWIN install dir; env and default paths patched out."""
    bindir = tmp_path / "STRUDWIN"
    bindir.mkdir()
    strudwin = bindir / "strudwin.exe"
    strudwin.write_bytes(b"MZ" + b"\0" * 100)
    import struds_preflight as shared
    monkeypatch.setattr(shared, "KNOWN_ROOTS", (str(bindir),))
    monkeypatch.setattr(shared, "IS_WINDOWS", False)
    monkeypatch.delenv("STRUDS_EXE", raising=False)
    monkeypatch.delenv("STRUDS_DESIGN_EXE", raising=False)
    monkeypatch.setattr(preflight.shutil, "which", lambda name: None)
    return bindir


class TestUsableExe:
    def test_missing_path(self, tmp_path):
        assert preflight.usable_exe(tmp_path / "nope.exe") is False

    def test_zero_byte_rejected(self, tmp_path):
        empty = tmp_path / "strudwin.exe"
        empty.write_bytes(b"")
        assert preflight.usable_exe(empty) is False

    def test_real_file_accepted(self, tmp_path):
        exe = tmp_path / "strudwin.exe"
        exe.write_bytes(b"MZ" + b"\0" * 10)
        assert preflight.usable_exe(exe) is True

    def test_none_and_garbage(self):
        assert preflight.usable_exe(None) is False
        assert preflight.usable_exe(12345) is False


class TestFindStrudsExe:
    @windows_only
    def test_finds_in_install_dir(self, fake_install):
        assert preflight.find_struds_exe() == str(fake_install / "strudwin.exe")

    def test_env_override_wins(self, fake_install, monkeypatch, tmp_path):
        custom = tmp_path / "custom" / "strudwin.exe"
        custom.parent.mkdir()
        custom.write_bytes(b"MZ" + b"\0" * 10)
        monkeypatch.setenv("STRUDS_EXE", str(custom))
        assert preflight.find_struds_exe() == str(custom)

    def test_unusable_env_does_not_fall_through(self, fake_install, monkeypatch):
        """An explicit STRUDS_EXE that is missing/empty fails loudly."""
        monkeypatch.setenv("STRUDS_EXE", str(fake_install / "missing.exe"))
        assert preflight.find_struds_exe() is None

    def test_zero_byte_default_rejected(self, fake_install):
        (fake_install / "strudwin.exe").write_bytes(b"")
        assert preflight.find_struds_exe() is None


class TestFindDesignExe:
    def test_finds_next_to_strudwin(self, fake_install):
        (fake_install / "design.exe").write_bytes(b"MZ" + b"\0" * 10)
        strudwin = str(fake_install / "strudwin.exe")
        assert preflight.find_design_exe(strudwin) == str(
            fake_install / "design.exe")

    def test_absent_returns_none(self, fake_install):
        assert preflight.find_design_exe(str(fake_install / "strudwin.exe")) is None

    def test_env_override(self, fake_install, monkeypatch, tmp_path):
        design = tmp_path / "elsewhere" / "design.exe"
        design.parent.mkdir()
        design.write_bytes(b"MZ" + b"\0" * 10)
        monkeypatch.setenv("STRUDS_DESIGN_EXE", str(design))
        assert preflight.find_design_exe() == str(design)


@pytest.mark.parametrize("elevated", [False, None])
def test_report_blocks_live_readiness_without_confirmed_elevation(tmp_path, monkeypatch, elevated):
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\0" * 100)
    monkeypatch.setattr(preflight.platform, "system", lambda: "Windows")
    monkeypatch.setattr(preflight, "missing_modules", lambda: [])
    monkeypatch.setattr(preflight, "find_struds_exe", lambda: str(exe))
    monkeypatch.setattr(preflight, "find_design_exe", lambda _exe: None)
    monkeypatch.setattr(preflight, "is_elevated", lambda: elevated)

    data = preflight.report()

    assert data["elevated"] is elevated
    assert data["live_ready"] is False
    assert any("PowerShell as Administrator" in reason
               for reason in data["blocking_reasons"])


@windows_only
class TestReport:
    def test_report_shape_includes_design_exe(self, fake_install, monkeypatch):
        monkeypatch.setattr(preflight, "is_elevated", lambda: True)
        data = preflight.report()
        assert "design_exe" in data
        assert data["struds_exe"] == str(fake_install / "strudwin.exe")
        assert data["live_ready"] is True

    def test_report_warns_when_design_missing(self, fake_install, monkeypatch):
        monkeypatch.setattr(preflight, "is_elevated", lambda: True)
        data = preflight.report()
        assert any("design.exe" in w for w in data["warnings"])


@windows_only
class TestPipelinePreflightReceipt:
    """--execute with an unusable STRUDS_EXE must write a PREFLIGHT_FAILED
    receipt to output/pipeline_state.json instead of hanging or exiting
    silently."""

    def test_missing_exe_writes_receipt(self, tmp_path, monkeypatch):
        import run_struds_pipeline as pipe

        monkeypatch.setenv("STRUDS_EXE", str(tmp_path / "missing" / "strudwin.exe"))
        monkeypatch.setattr(pipe, "STRUDS",
                            str(tmp_path / "missing" / "strudwin.exe"))
        monkeypatch.setattr(pipe, "PROJ", str(ROOT / "design-projects/rajat-villa/input"))
        state_file = tmp_path / "pipeline_state.json"
        monkeypatch.setattr(pipe, "_state_path", lambda: state_file)
        # skip the run-attestation gate: it exits before preflight problems
        monkeypatch.setattr(
            "tools.run_state.require_open",
            lambda run_id: {"agent": "test", "runbook_version": 1})

        rc = pipe.main(["--phase", "1", "--execute", "--run-id", "testrun"])
        assert rc == pipe.EXIT_PREFLIGHT_FAIL
        rec = json.loads(state_file.read_text(encoding="utf-8"))
        assert rec["status"] == "PREFLIGHT_FAILED"
        assert "strudwin.exe" in rec["detail"]

    def test_phase4_requires_design_exe(self, tmp_path, monkeypatch):
        import run_struds_pipeline as pipe
        from tools import preflight as pf

        bindir = tmp_path / "STRUDWIN"
        bindir.mkdir()
        strudwin = bindir / "strudwin.exe"
        strudwin.write_bytes(b"MZ" + b"\0" * 100)
        # no design.exe in the install dir, defaults patched to nothing
        import struds_preflight as shared
        monkeypatch.setattr(shared, "KNOWN_ROOTS", (str(strudwin.parent),))
        monkeypatch.setattr(pf.shutil, "which", lambda name: None)
        monkeypatch.setattr(pipe, "STRUDS", str(strudwin))
        monkeypatch.setattr(pipe, "PROJ",
                            str(ROOT / "design-projects/rajat-villa/input"))
        state_file = tmp_path / "pipeline_state.json"
        monkeypatch.setattr(pipe, "_state_path", lambda: state_file)
        # skip the run-attestation gate: it exits before preflight problems
        monkeypatch.setattr(
            "tools.run_state.require_open",
            lambda run_id: {"agent": "test", "runbook_version": 1})

        rc = pipe.main(["--phase", "4", "--execute", "--run-id", "testrun"])
        assert rc == pipe.EXIT_PREFLIGHT_FAIL
        rec = json.loads(state_file.read_text(encoding="utf-8"))
        assert rec["status"] == "PREFLIGHT_FAILED"
        assert "design.exe" in rec["detail"]
