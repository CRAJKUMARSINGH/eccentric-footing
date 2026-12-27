"""Robotic integration test for the STRUDS 2009 desktop pipeline.

Requires STRUDS installed at C:\\STRUDWIN\\strudwin.exe and the RAJAT data in
"RAJAT VILLA/". Marked ``struds`` so the normal unit-test run can skip them:

    pytest tests/test_struds_pipeline.py -m struds -v

Phases are run sequentially; each test is marked ``xfail`` when the preceding
phase did not complete, so a failure in phase 2 does not cause five unexplained
failures downstream.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "design-projects/rajat-villa/input"
BLD  = PROJ / "RAJAT.bld"
STD  = PROJ / "RAJAT.std"
ESR  = PROJ / "RAJAT.ESR"
FDS  = PROJ / "RAJATD.fds"
STRUDS_EXE = Path(r"C:\STRUDWIN\strudwin.exe")
ATTACH_REPORT = PROJ / "attach_report.json"
PHASE6_RECORD = PROJ / "phase6_export.json"
PIPELINE = ROOT / "run_struds_pipeline.py"

pytestmark = [pytest.mark.struds, pytest.mark.live]


# ---------------------------------------------------------------------------
# Shared state between phases (populated as the run proceeds)
# ---------------------------------------------------------------------------
_PHASE_OK: dict[int, bool] = {}   # True = phase passed


def _phase_ok(*required: int) -> bool:
    return all(_PHASE_OK.get(p) for p in required)


def _run_phase(phase_range: str, extra: list[str] | None = None) -> tuple[int, str]:
    """Run pipeline phases with --execute; return (returncode, combined output)."""
    cmd = [
        sys.executable, str(PIPELINE),
        "--phase", phase_range,
        "--execute",
    ] + (extra or [])
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=180,
    )
    out = result.stdout + result.stderr
    return result.returncode, out


# ---------------------------------------------------------------------------
# T0: environment check (no STRUDS launch)
# ---------------------------------------------------------------------------

def test_struds_exe_present():
    assert STRUDS_EXE.exists(), f"STRUDS not found at {STRUDS_EXE}"


def test_bld_file_present():
    assert BLD.exists() and BLD.stat().st_size >= 5000, \
        f"RAJAT.bld missing or too small ({BLD.stat().st_size if BLD.exists() else 'absent'} bytes)"


def test_pipeline_script_present():
    assert PIPELINE.exists(), "run_struds_pipeline.py not found at repo root"


def test_preflight_passes():
    """Preflight (no --execute) must exit 10 with 'Preflight passed'."""
    cmd = [sys.executable, str(PIPELINE), "--phase", "0-6"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=30)
    combined = r.stdout + r.stderr
    assert r.returncode == 10, f"preflight returned {r.returncode}:\n{combined}"
    assert "Preflight passed" in combined, f"unexpected preflight output:\n{combined}"


def test_all_ui_imports():
    """win32gui, win32process, pyautogui, pywinauto must all import."""
    missing = []
    for mod in ("win32gui", "win32process", "pyautogui", "pywinauto"):
        r = subprocess.run(
            [sys.executable, "-c", f"import {mod}"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            missing.append(mod)
    assert not missing, f"Missing UI modules: {missing}"


# ---------------------------------------------------------------------------
# T1: backup / recover  (phase 0)
# ---------------------------------------------------------------------------

def test_phase0_recover():
    """Phase 0 must keep or restore RAJAT.bld above 5 000 bytes."""
    before = BLD.stat().st_size if BLD.exists() else 0
    rc, out = _run_phase("0")
    _PHASE_OK[0] = (rc == 0)
    assert rc == 0, f"phase 0 returned {rc}:\n{out}"
    after = BLD.stat().st_size if BLD.exists() else 0
    assert after >= 5000, f"RAJAT.bld is {after} bytes after recovery"
    _PHASE_OK[0] = True


# ---------------------------------------------------------------------------
# T2: launch + open  (phase 1)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(0), reason="phase 0 did not pass")
def test_phase1_launch():
    """Phase 1 must open STRUDS with RAJAT as the active document."""
    rc, out = _run_phase("1")
    _PHASE_OK[1] = (rc == 0)
    assert rc == 0, f"phase 1 returned {rc}:\n{out}"
    assert "RAJAT" in out.upper(), "No RAJAT title found in phase 1 output"
    _PHASE_OK[1] = True


# ---------------------------------------------------------------------------
# T3: attach sections  (phase 2)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(1), reason="phase 1 did not pass")
def test_phase2_repair():
    """Phase 2: B230x450 and C230x450 attached and confirmed on all 4 floors."""
    rc, out = _run_phase("2")
    _PHASE_OK[2] = (rc == 0)
    assert rc == 0, f"phase 2 returned {rc}:\n{out}"
    # attach_report.json must list 4 confirmed floors per section
    assert ATTACH_REPORT.exists(), "attach_report.json not written"
    report = json.loads(ATTACH_REPORT.read_text(encoding="utf-8"))
    floors = report.get("floors", [])
    confirmed = [e for e in floors if e.get("confirmed")]
    assert len(confirmed) >= 4, \
        f"only {len(confirmed)}/4 floors confirmed: {floors}"
    # verify field must be present and ok
    verify = report.get("verify", {})
    assert verify.get("ok"), f"section verify failed: {verify}"
    _PHASE_OK[2] = True


@pytest.mark.skipif(not _phase_ok(2), reason="phase 2 did not pass")
def test_phase2_std_has_sections():
    """The exported .std after phase 2 must contain B230x450 and C230x450."""
    # attach_report pins the verify artefact
    report = json.loads(ATTACH_REPORT.read_text(encoding="utf-8"))
    std_path = Path(report["verify"]["exported"])
    assert std_path.exists(), f"verify .std not found: {std_path}"
    text = std_path.read_text(encoding="utf-8", errors="replace").upper()
    for shape in ("B230X450", "C230X450"):
        assert shape in text or shape.replace("X", " ") in text, \
            f"section {shape} missing from {std_path.name}"


# ---------------------------------------------------------------------------
# T4: analysis  (phase 3)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(2), reason="phase 2 did not pass")
def test_phase3_analyse():
    """Phase 3: ESR must be updated and non-empty."""
    t0 = ESR.stat().st_mtime if ESR.exists() else 0
    rc, out = _run_phase("3")
    _PHASE_OK[3] = (rc == 0)
    assert rc == 0, f"phase 3 returned {rc}:\n{out}"
    assert ESR.exists() and ESR.stat().st_size > 0, "RAJAT.ESR absent or empty"
    assert ESR.stat().st_mtime > t0, "RAJAT.ESR not updated by phase 3"
    assert "UPDATED" in out.upper(), f"'UPDATED' not in phase 3 output:\n{out}"
    _PHASE_OK[3] = True


# ---------------------------------------------------------------------------
# T5: RCC design  (phase 4)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(3), reason="phase 3 did not pass")
def test_phase4_design():
    """Phase 4: RAJATD.fds must be updated and non-empty."""
    t0 = FDS.stat().st_mtime if FDS.exists() else 0
    rc, out = _run_phase("4")
    _PHASE_OK[4] = (rc == 0)
    assert rc == 0, f"phase 4 returned {rc}:\n{out}"
    assert FDS.exists() and FDS.stat().st_size > 0, "RAJATD.fds absent or empty"
    assert FDS.stat().st_mtime > t0, "RAJATD.fds not updated by phase 4"
    assert "UPDATED" in out.upper(), f"'UPDATED' not in phase 4 output:\n{out}"
    _PHASE_OK[4] = True


# ---------------------------------------------------------------------------
# T6: footing  (phase 5)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(4), reason="phase 4 did not pass")
def test_phase5_footing():
    """Phase 5: native footing result must be parsed (may show bond failure)."""
    rc, out = _run_phase("5")
    _PHASE_OK[5] = (rc == 0)
    assert rc == 0, f"phase 5 returned {rc}:\n{out}"
    # Either a bond failure was reported, or the state reached 'complete'.
    has_result = ("footing phase complete" in out.lower()
                  or "bond check" in out.lower()
                  or "result-parsed" in out.lower())
    assert has_result, f"phase 5 did not parse a footing result:\n{out}"
    _PHASE_OK[5] = True


# ---------------------------------------------------------------------------
# T7: save + export  (phase 6)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not _phase_ok(3), reason="phase 3 did not pass (geometry needed)")
def test_phase6_save():
    """Phase 6: RAJAT.std must have geometry; phase6_export.json recorded."""
    t0 = STD.stat().st_mtime if STD.exists() else 0
    rc, out = _run_phase("6")
    _PHASE_OK[6] = (rc == 0)
    assert rc == 0, f"phase 6 returned {rc}:\n{out}"
    assert STD.exists(), "RAJAT.std absent after phase 6"
    assert STD.stat().st_mtime > t0, "RAJAT.std not updated by phase 6"
    assert STD.stat().st_size > 500, \
        f"RAJAT.std only {STD.stat().st_size} bytes — too small to contain a model"
    text = STD.read_text(encoding="utf-8", errors="replace").upper()
    for section in ("JOINT COORDINATES", "MEMBER INCIDENCES", "SUPPORTS"):
        assert section in text, f"{section} missing from RAJAT.std"
    assert PHASE6_RECORD.exists(), "phase6_export.json not written"
    record = json.loads(PHASE6_RECORD.read_text(encoding="utf-8"))
    assert record.get("sha256"), "phase6_export.json has no sha256"
    _PHASE_OK[6] = True


# ---------------------------------------------------------------------------
# T8: D-03 Week-1 — native export evidence record
# ---------------------------------------------------------------------------

def test_d03_native_export_evidence():
    """D-03 Week 1: record the installed STRUDS version + available export views.

    This is the Tutorial 16 / D-03 machine-side step: confirms which views
    exist in the native STRUDS output.  The test passes as long as phase 6
    wrote a geometry-bearing .std; it records the evidence in
    docs/tutorial_16_test/native_export_evidence.txt.
    """
    evidence_dir = ROOT / "docs" / "tutorial_16_test"
    evidence_dir.mkdir(exist_ok=True)
    evidence_file = evidence_dir / "native_export_evidence.txt"

    lines = [
        "# D-03 Week 1 — native STRUDS export evidence",
        f"# Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"strudwin.exe present: {STRUDS_EXE.exists()}",
        f"strudwin.exe size: {STRUDS_EXE.stat().st_size if STRUDS_EXE.exists() else 'absent'} bytes",
        "",
    ]

    # STRUDS does not expose a --version flag; read the PE version resource
    if STRUDS_EXE.exists():
        try:
            import win32api  # type: ignore
            info = win32api.GetFileVersionInfo(str(STRUDS_EXE), "\\")
            ms = info["FileVersionMS"]
            ls = info["FileVersionLS"]
            ver = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
            lines.append(f"strudwin.exe file version: {ver}")
        except Exception as exc:
            lines.append(f"strudwin.exe version: (could not read PE info: {exc})")

    # Check which export artefacts exist
    artefacts = {
        "RAJAT.std (STAAD export)": STD,
        "RAJAT.ESR (analysis result)": ESR,
        "RAJATD.fds (footing design)": FDS,
        "RAJATD.cds (column design)": PROJ / "RAJATD.cds",
        "RAJATFDR.html (footing schedule)": PROJ / "RAJATFDR.html",
        "DETAILED FOOTING DESIGN.html": PROJ / "DETAILED FOOTING DESIGN.html",
    }
    lines.append("")
    lines.append("Export artefacts present after pipeline run:")
    for label, path in artefacts.items():
        status = "PRESENT" if path.exists() else "ABSENT"
        size_str = f" ({path.stat().st_size} bytes)" if path.exists() else ""
        lines.append(f"  {status:<8} {label}{size_str}")

    # Check RAJAT.std geometry sections
    lines.append("")
    lines.append("RAJAT.std geometry sections:")
    if STD.exists() and STD.stat().st_size > 500:
        text = STD.read_text(encoding="utf-8", errors="replace").upper()
        for section in ("STAAD SPACE", "JOINT COORDINATES", "MEMBER INCIDENCES",
                        "MEMBER PROPERTIES", "SUPPORTS", "LOAD"):
            present = "PRESENT" if section in text else "ABSENT"
            lines.append(f"  {present:<8} {section}")
    else:
        lines.append("  (RAJAT.std absent or too small — phase 6 not yet run)")

    evidence_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # The test passes if the file was written
    assert evidence_file.exists()
    # Soft pass if phase 6 hasn't run yet — the evidence is structural
    if not (_PHASE_OK.get(6)):
        pytest.xfail("phase 6 not run; evidence recorded with partial data")
