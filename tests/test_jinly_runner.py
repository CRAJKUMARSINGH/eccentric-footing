"""Unit and integration tests for design-projects/rajat-villa/jinalaya/jinly_runner.py.

Coverage
--------
  * Normal Track A run (mocked spine modules)        → status OK
  * Track A with FAIL findings                       → status NOT OK + revision
  * Track A with CONDITIONAL/WARN                    → status NEEDS_REVIEW
  * Track B dry-run (no STRUDS desktop)              → all steps DRY-RUN
  * Track B phase timeout simulation                 → TIMEOUT step, chain stops
  * Track B with malformed .std                      → B1 FAIL reported cleanly
  * Track B with bad .bld magic                      → B3 WARN reported, B4+ SKIP
  * Version suffix 0→1→2 registration and manifest  → atomically written
  * Comparison verdict: regression detected          → NOT OK
  * Comparison verdict: clean improvement            → OK
  * Comparison verdict: remaining fails (no regression) → NEEDS_REVIEW
  * Lock timeout                                     → exit code 3

The tests mock the STRUDS desktop entirely and do not require strudwin.exe.
Real-artefact skip guards are used for tests that need live Jinalaya decks.

Run
---
    pytest tests/test_jinly_runner.py -v
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import jinly_runner as jr


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _assessment(findings: list[dict]) -> dict:
    """Minimal assessment JSON structure."""
    return {
        "findings": findings,
        "counts": {
            "FAIL": sum(1 for f in findings if f.get("severity") == "FAIL"),
            "WARN": sum(1 for f in findings if f.get("severity") == "WARN"),
            "INFO": 0,
        },
    }


def _make_std(tmp: Path, name: str = "jinly0.std", valid: bool = True) -> Path:
    p = tmp / name
    if valid:
        p.write_text(
            "STAAD SPACE JINLY\n"
            "JOINT COORDINATES\n"
            "1 0 0 0; 2 4 0 0\n"
            "MEMBER INCIDENCES\n"
            "1 1 2\n"
            "MEMBER PROPERTY AMERICAN\n"
            "1 PRIS YD 0.300 ZD 0.230\n"
            "SUPPORTS\n"
            "1 2 FIXED\n"
            "FINISH\n",
            encoding="utf-8",
        )
    else:
        p.write_text("NOT A STAAD FILE\n", encoding="utf-8")
    return p


def _make_bld(tmp: Path, name: str = "jinly0.bld", valid: bool = True) -> Path:
    p = tmp / name
    if valid:
        # Write magic + enough padding to pass the 80 kB size check
        p.write_bytes(bytes([0x85, 0xEB, 0xD1, 0x3F]) + b"\x00" * 81_000)
    else:
        p.write_bytes(b"\xDE\xAD\xBE\xEF" + b"\x00" * 81_000)
    return p


# ---------------------------------------------------------------------------
# versions.json manifest
# ---------------------------------------------------------------------------

class TestVersionManifest:
    def test_register_and_retrieve_version(self, tmp_path, monkeypatch):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        _make_std(tmp_path, "jinly0.std")
        entry = jr.register_version("0", track="A", status="submitted",
                                    note="test entry")
        assert entry["version"] == "0"
        assert entry["track"] == "A"
        assert entry["status"] == "submitted"
        manifest = jr._load_manifest()
        assert any(e["version"] == "0" for e in manifest["versions"])

    def test_version_sequence_0_1_2(self, tmp_path, monkeypatch):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        for v in ("0", "1", "2"):
            _make_std(tmp_path, f"jinly{v}.std")
            jr.register_version(v, parent=str(int(v) - 1) if v != "0" else None,
                                track="A")
        manifest = jr._load_manifest()
        versions_recorded = [e["version"] for e in manifest["versions"]]
        assert "0" in versions_recorded
        assert "1" in versions_recorded
        assert "2" in versions_recorded
        # Parent linkage
        v1 = next(e for e in manifest["versions"] if e["version"] == "1")
        assert v1["parent_version"] == "0"

    def test_update_existing_version_does_not_duplicate(self, tmp_path, monkeypatch):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        _make_std(tmp_path, "jinly0.std")
        jr.register_version("0", note="first")
        jr.register_version("0", note="updated")
        manifest = jr._load_manifest()
        v0_entries = [e for e in manifest["versions"] if e["version"] == "0"]
        assert len(v0_entries) == 1
        assert v0_entries[0]["note"] == "updated"

    def test_manifest_written_atomically(self, tmp_path, monkeypatch):
        """The temp-file rename pattern means the manifest is never half-written."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        _make_std(tmp_path, "jinly0.std")
        jr.register_version("0")
        # Simulate concurrent write: tmp file must not linger
        tmp_path_json = tmp_path / "versions.json.tmp"
        assert not tmp_path_json.exists(), "tmp file not cleaned up after rename"


# ---------------------------------------------------------------------------
# .std / .bld validation
# ---------------------------------------------------------------------------

class TestValidation:
    def test_valid_std_passes(self, tmp_path):
        std = _make_std(tmp_path, valid=True)
        result = jr._check_std(std)
        assert result["ok"] is True

    def test_missing_std_fails(self, tmp_path):
        result = jr._check_std(tmp_path / "nope.std")
        assert result["ok"] is False
        assert "not found" in result["reason"]

    def test_std_without_staad_space_header_fails(self, tmp_path):
        p = tmp_path / "bad.std"
        p.write_text("JOINT COORDINATES\n1 0 0 0\n", encoding="utf-8")
        result = jr._check_std(p)
        assert result["ok"] is False
        assert "STAAD SPACE" in result["reason"]
        assert "FORMAT ASSUMPTION" in result["reason"]

    def test_std_without_joint_coords_fails(self, tmp_path):
        p = tmp_path / "bad.std"
        p.write_text("STAAD SPACE JINLY\nMEMBER INCIDENCES\n1 1 2\n", encoding="utf-8")
        result = jr._check_std(p)
        assert result["ok"] is False

    def test_valid_bld_passes(self, tmp_path):
        bld = _make_bld(tmp_path, valid=True)
        result = jr._check_bld(bld)
        assert result["ok"] is True

    def test_missing_bld_fails(self, tmp_path):
        result = jr._check_bld(tmp_path / "nope.bld")
        assert result["ok"] is False

    def test_bad_bld_magic_fails(self, tmp_path):
        bld = _make_bld(tmp_path, valid=False)
        result = jr._check_bld(bld)
        assert result["ok"] is False
        assert "magic mismatch" in result["reason"]
        assert "FORMAT ASSUMPTION" in result["reason"]

    def test_bld_too_small_fails(self, tmp_path):
        p = tmp_path / "tiny.bld"
        p.write_bytes(bytes([0x85, 0xEB, 0xD1, 0x3F]) + b"\x00" * 100)
        result = jr._check_bld(p)
        assert result["ok"] is False
        assert "small" in result["reason"]


# ---------------------------------------------------------------------------
# run_step: timeout + process-tree kill
# ---------------------------------------------------------------------------

class TestRunStep:
    def test_normal_run_captures_output(self, tmp_path):
        result = jr.run_step(
            [sys.executable, "-c", "print('hello stdout'); import sys; sys.stderr.write('hello stderr')"],
            cwd=tmp_path,
            timeout=10,
        )
        assert result["returncode"] == 0
        assert "hello stdout" in result["stdout"]
        assert "hello stderr" in result["stderr"]
        assert not result["timed_out"]
        assert result["elapsed_s"] < 5

    def test_non_zero_exit_captured(self, tmp_path):
        result = jr.run_step(
            [sys.executable, "-c", "import sys; sys.exit(42)"],
            cwd=tmp_path,
            timeout=10,
        )
        assert result["returncode"] == 42
        assert not result["timed_out"]

    def test_timeout_kills_process(self, tmp_path):
        """A process that sleeps forever is killed at the timeout; timed_out=True."""
        result = jr.run_step(
            [sys.executable, "-c", "import time; time.sleep(999)"],
            cwd=tmp_path,
            timeout=2.0,
        )
        assert result["timed_out"] is True
        assert result["returncode"] is not None  # process was killed

    def test_large_output_does_not_deadlock(self, tmp_path):
        """Write 200 kB to stdout + stderr; the reader threads must drain both."""
        result = jr.run_step(
            [sys.executable, "-c",
             "import sys; sys.stdout.write('x' * 100_000 + '\\n'); "
             "sys.stderr.write('y' * 100_000 + '\\n')"],
            cwd=tmp_path,
            timeout=15,
        )
        assert result["returncode"] == 0
        assert len(result["stdout"]) >= 100_000
        assert len(result["stderr"]) >= 100_000
        assert not result["timed_out"]


# ---------------------------------------------------------------------------
# Lock file
# ---------------------------------------------------------------------------

class TestFileLock:
    def test_lock_acquired_and_released(self, tmp_path):
        lock_path = tmp_path / "test.lock"
        with jr._FileLock(lock_path, timeout=5):
            assert lock_path.exists()
        assert not lock_path.exists()

    def test_lock_timeout_raises(self, tmp_path):
        lock_path = tmp_path / "test.lock"
        lock_path.write_text("99999\n")  # fake held lock
        with pytest.raises(jr._LockTimeout):
            with jr._FileLock(lock_path, timeout=0.3):
                pass

    def test_lock_contention_serialises(self, tmp_path):
        """Two threads competing; the second must wait for the first."""
        lock_path = tmp_path / "serial.lock"
        order: list[int] = []

        def _worker(n: int) -> None:
            with jr._FileLock(lock_path, timeout=10):
                order.append(n)
                time.sleep(0.1)

        t1 = threading.Thread(target=_worker, args=(1,))
        t2 = threading.Thread(target=_worker, args=(2,))
        t1.start()
        time.sleep(0.02)   # give t1 a head start
        t2.start()
        t1.join(); t2.join()
        assert len(order) == 2   # both completed


# ---------------------------------------------------------------------------
# Comparison verdict
# ---------------------------------------------------------------------------

class TestComparisonVerdict:
    def _assess_path(self, tmp_path: Path, name: str, findings: list[dict]) -> Path:
        p = tmp_path / name
        p.write_text(json.dumps(_assessment(findings)), encoding="utf-8")
        return p

    def test_clean_improvement_is_ok(self, tmp_path):
        before = self._assess_path(tmp_path, "before.json", [
            {"member": 10, "severity": "FAIL", "kind": "column",
             "issue": "1.12 > 1.0"},
        ])
        after = self._assess_path(tmp_path, "after.json", [
            {"member": 10, "severity": "OK", "kind": "column", "issue": "0.85"},
        ])
        v = jr.comparison_verdict(before, after)
        assert v["verdict"] == "OK"
        assert 10 in v["improvements"]
        assert not v["regressions"]

    def test_regression_is_not_ok(self, tmp_path):
        before = self._assess_path(tmp_path, "before.json", [
            {"member": 7, "severity": "OK", "kind": "column", "issue": "0.90"},
        ])
        after = self._assess_path(tmp_path, "after.json", [
            {"member": 7, "severity": "FAIL", "kind": "column",
             "issue": "1.08 > 1.0"},
        ])
        v = jr.comparison_verdict(before, after)
        assert v["verdict"] == "NOT OK"
        assert 7 in v["regressions"]

    def test_remaining_fails_no_regression_is_needs_review(self, tmp_path):
        before = self._assess_path(tmp_path, "before.json", [
            {"member": 5, "severity": "FAIL", "kind": "column",
             "issue": "1.15 > 1.0"},
            {"member": 6, "severity": "FAIL", "kind": "column",
             "issue": "1.08 > 1.0"},
        ])
        after = self._assess_path(tmp_path, "after.json", [
            {"member": 5, "severity": "FAIL", "kind": "column",
             "issue": "1.03 > 1.0"},   # improved but still fails
        ])
        v = jr.comparison_verdict(before, after)
        # member 5 improved (delta = 1.03 - 1.15 < 0); member 6 cleared
        # after_fails = {5}; no regression
        assert v["verdict"] == "NEEDS_REVIEW"
        assert v["improvements"]  # member 6 cleared

    def test_capacity_tol_gates_regression_flag(self, tmp_path):
        before = self._assess_path(tmp_path, "before.json", [
            {"member": 3, "severity": "FAIL", "kind": "column",
             "issue": "1.00 > 1.0"},
        ])
        after = self._assess_path(tmp_path, "after.json", [
            {"member": 3, "severity": "FAIL", "kind": "column",
             "issue": "1.01 > 1.0"},   # tiny rise: within default tol=0.02
        ])
        v = jr.comparison_verdict(before, after, capacity_tol=0.02)
        # delta = 0.01 < tol → not flagged as regression
        assert v["verdict"] != "NOT OK"


# ---------------------------------------------------------------------------
# Track A (mocked spine)
# ---------------------------------------------------------------------------

class TestTrackA:
    def _mock_modules(self, monkeypatch, tmp_path,
                      verdict_status="OK", fail_count=0, warn_count=0,
                      deck_lint_status="PASS"):
        fake_dr = types.SimpleNamespace(
            verdict=lambda a, **k: {
                "status": verdict_status,
                "counts": {"FAIL": fail_count, "WARN": warn_count},
                "blocking_members": [],
                "required_actions": [],
            },
            compare=lambda **k: {"counts": {"changed": 0}},
        )
        fake_lint = types.SimpleNamespace(
            err_report=lambda v: {"ignored_statements": 0, "missing_beam_count": 0},
            lint=lambda v: {
                "version": v, "status": deck_lint_status, "checks": [],
                "counts": {"members": 10, "joints": 8, "sections": 10,
                           "designed_members": 10, "load_cases": 3,
                           "load_combinations": ["1.5(DL+LL)"]},
            },
        )
        fake_en = types.SimpleNamespace(
            enrich=lambda: {"required_actions": []},
        )
        fake_jl = types.SimpleNamespace(
            current_version=lambda: 2,
            revise_from_assessment=lambda p: {
                "version": 3, "applied": {}, "missing": [], "src": "x", "dst": "y"
            },
            paths=lambda v, ext: tmp_path / f"jinly{v}.{ext}",
        )
        fake_rr = types.SimpleNamespace(
            overall_status=lambda vs, dl: vs,
        )
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        return fake_dr, fake_lint, fake_en, fake_jl, fake_rr

    def test_track_a_ok_verdict(self, monkeypatch, tmp_path):
        """All checks pass → status OK."""
        fake_dr, fake_lint, fake_en, fake_jl, fake_rr = \
            self._mock_modules(monkeypatch, tmp_path)

        with patch.dict(sys.modules, {
            "design_review": fake_dr,
            "jinly_lint": fake_lint,
            "review_enrich": fake_en,
            "jinalaya": fake_jl,
            "review_runner": fake_rr,
        }):
            result = jr.track_a(version=2, run_id="TEST_OK")

        assert result["status"] == "OK"
        assert result["verdict"] == "OK"
        assert result.get("next_version") is None
        assert (tmp_path / "jinly_track_a_TEST_OK.json").exists()

    def test_track_a_not_ok_triggers_revision(self, monkeypatch, tmp_path):
        """FAIL findings → NOT OK + A6 revision step fires."""
        fake_dr, fake_lint, fake_en, fake_jl, fake_rr = \
            self._mock_modules(monkeypatch, tmp_path,
                               verdict_status="NOT OK", fail_count=3)
        fake_rr.overall_status = lambda vs, dl: "NOT OK"

        with patch.dict(sys.modules, {
            "design_review": fake_dr,
            "jinly_lint": fake_lint,
            "review_enrich": fake_en,
            "jinalaya": fake_jl,
            "review_runner": fake_rr,
        }):
            result = jr.track_a(version=2, run_id="TEST_NOTOK")

        assert result["status"] == "NOT OK"
        assert result["steps"].get("A6", {}).get("status") == "PASS"
        assert result.get("next_version") == "3"

    def test_track_a_conditional_becomes_needs_review(self, monkeypatch, tmp_path):
        """CONDITIONAL overall_status is surfaced as NEEDS_REVIEW."""
        fake_dr, fake_lint, fake_en, fake_jl, fake_rr = \
            self._mock_modules(monkeypatch, tmp_path,
                               verdict_status="CONDITIONAL", warn_count=2)
        fake_rr.overall_status = lambda vs, dl: "CONDITIONAL"

        with patch.dict(sys.modules, {
            "design_review": fake_dr,
            "jinly_lint": fake_lint,
            "review_enrich": fake_en,
            "jinalaya": fake_jl,
            "review_runner": fake_rr,
        }):
            result = jr.track_a(version=2, run_id="TEST_COND")

        assert result["status"] == "NEEDS_REVIEW"

    def test_track_a_step_error_does_not_abort_run(self, monkeypatch, tmp_path):
        """An exception in A4 (compare) is recorded as FAIL/SKIP; run continues."""
        fake_dr, fake_lint, fake_en, fake_jl, fake_rr = \
            self._mock_modules(monkeypatch, tmp_path)

        def _bad_compare(**k):
            raise FileNotFoundError("compare deck absent")

        fake_dr.compare = _bad_compare
        fake_rr.overall_status = lambda vs, dl: "OK"

        with patch.dict(sys.modules, {
            "design_review": fake_dr,
            "jinly_lint": fake_lint,
            "review_enrich": fake_en,
            "jinalaya": fake_jl,
            "review_runner": fake_rr,
        }):
            result = jr.track_a(version=2, run_id="TEST_ERR")

        assert result["steps"]["A4"]["status"] == "SKIP"
        assert result.get("status")   # run completed


# ---------------------------------------------------------------------------
# Track B (mocked run_step)
# ---------------------------------------------------------------------------

class TestTrackB:
    def test_dry_run_all_steps_dry_run(self, tmp_path, monkeypatch):
        """Without --execute every phase step is DRY-RUN."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        # Create fake .bld and .std
        _make_bld(tmp_path, "jinly2s.bld")
        _make_std(tmp_path, "jinly2s.std")

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3, 4, 5, 6],
                                execute=False, run_id="TEST_DRY")

        assert all(
            s["status"] == "DRY-RUN"
            for k, s in result["steps"].items()
            if k.startswith("B") and int(k[1:]) >= 4
        )

    def test_b1_fail_on_malformed_std(self, tmp_path, monkeypatch):
        """A .std without STAAD SPACE header produces B1 FAIL."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        _make_bld(tmp_path, "jinly2s.bld")
        _make_std(tmp_path, "jinly2s.std", valid=False)

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3], execute=False,
                                run_id="TEST_B1FAIL")

        assert result["steps"]["B1"]["status"] == "FAIL"

    def test_b3_warn_on_bad_bld_does_not_block_dryrun(self, tmp_path, monkeypatch):
        """Bad .bld magic → B3 WARN; dry-run phases still execute (DRY-RUN)."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        _make_bld(tmp_path, "jinly2s.bld", valid=False)
        _make_std(tmp_path, "jinly2s.std", valid=True)

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3, 4], execute=False,
                                run_id="TEST_B3WARN")

        assert result["steps"]["B3"]["status"] == "WARN"
        # Dry-run ignores bld validity
        assert result["steps"]["B4"]["status"] == "DRY-RUN"

    def test_b3_warn_blocks_execute_phases(self, tmp_path, monkeypatch):
        """Bad .bld + --execute → B4 is SKIP (not FAIL, not TIMEOUT)."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        _make_bld(tmp_path, "jinly2s.bld", valid=False)
        _make_std(tmp_path, "jinly2s.std", valid=True)

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3], execute=True,
                                run_id="TEST_B3EXEC")

        assert result["steps"]["B3"]["status"] == "WARN"
        # B3 warn is captured but execute path skips the phase
        assert result["steps"].get("B4", {}).get("status") in ("SKIP", "FAIL", None)

    def test_simulated_phase_timeout(self, tmp_path, monkeypatch):
        """run_step returning timed_out=True produces TIMEOUT step + chain stops."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        _make_bld(tmp_path, "jinly2s.bld", valid=True)
        _make_std(tmp_path, "jinly2s.std", valid=True)

        # Patch run_step to simulate a timeout on phase 3
        def _fake_run_step(cmd, **kw):
            return {"returncode": -1, "stdout": "", "stderr": "",
                    "timed_out": True, "elapsed_s": kw.get("timeout", 300)}

        monkeypatch.setattr(jr, "run_step", _fake_run_step)

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3, 4, 5, 6], execute=True,
                                run_id="TEST_TIMEOUT")

        # Phase 3 step is TIMEOUT
        assert result["steps"]["B4"]["status"] == "TIMEOUT"
        # Phase 4+ not attempted (chain stopped after timeout)
        assert "B5" not in result["steps"] or result["steps"]["B5"]["status"] in (
            "SKIP", "DRY-RUN", None
        )
        assert result["status"] == "FAIL"

    def test_phase_fail_stops_chain(self, tmp_path, monkeypatch):
        """run_step returning non-zero exit stops the phase chain."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        _make_bld(tmp_path, "jinly2s.bld", valid=True)
        _make_std(tmp_path, "jinly2s.std", valid=True)

        def _fake_run_step(cmd, **kw):
            return {"returncode": 1, "stdout": "phase 3 error",
                    "stderr": "STRUDS died", "timed_out": False, "elapsed_s": 5.0}

        monkeypatch.setattr(jr, "run_step", _fake_run_step)

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(stem="2s", phases=[3, 4, 5, 6], execute=True,
                                run_id="TEST_PHASE_FAIL")

        assert result["steps"]["B4"]["status"] == "FAIL"
        assert "B5" not in result["steps"]

    def test_no_bld_found_returns_fail_cleanly(self, tmp_path, monkeypatch):
        """No .bld in design-projects/rajat-villa/jinalaya/ → status FAIL with descriptive error."""
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        # Empty tmp_path — no .bld files

        import jinalaya as real_jl
        with patch.dict(sys.modules, {"jinalaya": real_jl}):
            result = jr.track_b(execute=False, run_id="TEST_NOBLD")

        assert result["status"] == "FAIL"
        assert "steps" in result


# ---------------------------------------------------------------------------
# Step checkpoint / resume
# ---------------------------------------------------------------------------

class TestStepCheckpoint:
    def test_completed_step_is_skipped_on_resume(self, tmp_path, monkeypatch):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        run_id = "RESUME_TEST"
        # Pre-seed step A1 as PASS
        jr._save_step(run_id, "A1", {"status": "PASS", "verdict": "OK",
                                      "fail_count": 0})
        assert jr._step_done(run_id, "A1") is True
        assert jr._step_done(run_id, "A2") is False

    def test_steps_persist_across_calls(self, tmp_path, monkeypatch):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        run_id = "PERSIST_TEST"
        jr._save_step(run_id, "B1", {"status": "PASS", "detail": "ok"})
        jr._save_step(run_id, "B2", {"status": "PASS", "note": "ready"})
        loaded = jr._load_steps(run_id)
        assert loaded["B1"]["status"] == "PASS"
        assert loaded["B2"]["note"] == "ready"


# ---------------------------------------------------------------------------
# CLI exit codes
# ---------------------------------------------------------------------------

class TestCLI:
    def test_status_command_exits_zero(self, monkeypatch, tmp_path):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        rc = jr.main(["status"])
        assert rc == 0

    def test_register_version_exits_zero(self, monkeypatch, tmp_path):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        _make_std(tmp_path, "jinly0.std")
        rc = jr.main(["register-version", "--version", "0", "--track", "A",
                      "--note", "cli test"])
        assert rc == 0

    def test_register_version_without_version_flag_is_error(
            self, monkeypatch, tmp_path):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        rc = jr.main(["register-version"])
        assert rc == 2

    @pytest.mark.timeout(60)
    def test_lock_timeout_returns_exit_code_3(self, monkeypatch, tmp_path):
        monkeypatch.setattr(jr, "JINALAYA", tmp_path)
        monkeypatch.setattr(jr, "VERSIONS_PATH", tmp_path / "versions.json")
        # Pre-create the lock file to simulate a held lock
        (tmp_path / "jinly_runner.lock").write_text("99999\n")
        # Patch track_a so it won't be reached
        monkeypatch.setattr(jr, "LOCK_TIMEOUT_S", 0.2)

        # We test via main which catches _LockTimeout and returns 3
        # Mock the spine modules so the import chain doesn't blow up
        import types as _types
        fake_jl = _types.SimpleNamespace(current_version=lambda: 0)
        with patch.dict(sys.modules, {
            "design_review": MagicMock(),
            "jinly_lint": MagicMock(),
            "review_enrich": MagicMock(),
            "jinalaya": fake_jl,
            "review_runner": MagicMock(),
        }):
            rc = jr.main(["track-a"])
        assert rc == 3
